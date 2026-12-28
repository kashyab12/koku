cmake_minimum_required(VERSION 3.20)
project(Koku LANGUAGES C CXX)

option(MAKO_CU_WORKER "Build the private pipe worker" ON)
option(MAKO_CU_ADAPTER "Build the native platform adapter" ON)
# AUTO is a request, never cache the outcome of discovery.
function(koku_backend name description)
    if(NOT DEFINED ${name})
        set(${name} AUTO CACHE STRING "${description} (AUTO, ON or OFF)")
    endif()
    string(TOUPPER "${${name}}" mode)
    if(mode MATCHES "^(1|YES|TRUE|Y)$")
        set(mode ON)
    elseif(mode MATCHES "^(0|NO|FALSE|N)$")
        set(mode OFF)
    elseif(NOT mode MATCHES "^(AUTO|ON|OFF)$")
        message(FATAL_ERROR "${name} must be AUTO, ON or OFF")
    endif()
    set(${name} "${mode}" PARENT_SCOPE)
endfunction()
koku_backend(MAKO_CU_METAL "Build Metal comparison and window capture")
koku_backend(MAKO_CU_VULKAN "Build Vulkan comparison")
koku_backend(MAKO_CU_STREAM "Build X11 or Windows capture with Vulkan")

find_package(Threads REQUIRED)
add_library(mako_client INTERFACE)
add_library(Mako::client ALIAS mako_client)
add_library(Koku::client ALIAS mako_client)
target_compile_features(mako_client INTERFACE cxx_std_20)
target_include_directories(mako_client INTERFACE client include)
target_link_libraries(mako_client INTERFACE Threads::Threads)

if(MAKO_CU_WORKER)
    add_executable(mako_worker engine/worker.cpp engine/bridge.c)
    add_executable(Mako::worker ALIAS mako_worker)
    add_executable(Koku::worker ALIAS mako_worker)
    set_target_properties(mako_worker PROPERTIES OUTPUT_NAME worker C_EXTENSIONS ON)
    target_compile_features(mako_worker PRIVATE c_std_11 cxx_std_20)
    target_link_libraries(mako_worker PRIVATE Threads::Threads ${CMAKE_DL_LIBS})
endif()

if(APPLE AND (MAKO_CU_ADAPTER OR NOT MAKO_CU_METAL STREQUAL OFF))
    # Keep the deployment floor local to this directory when embedded.
    if(NOT CMAKE_OSX_DEPLOYMENT_TARGET)
        set(CMAKE_OSX_DEPLOYMENT_TARGET 14.4)
    endif()
endif()

if(MAKO_CU_ADAPTER)
    if(WIN32)
        # Keep the standalone Windows build's test option out of the parent.
        function(mako_windows_adapter)
            set(BUILD_TESTING OFF)
            add_subdirectory(platform/windows)
        endfunction()
        mako_windows_adapter()
    elseif(APPLE)
        enable_language(OBJC)
        add_library(md_driver SHARED platform/macos/Driver.m
            platform/macos/Capture.m platform/macos/Input.m)
        target_include_directories(md_driver PUBLIC include)
        target_compile_options(md_driver PRIVATE -fobjc-arc)
        target_link_options(md_driver PRIVATE "LINKER:-exported_symbol,_md_*")
        target_link_libraries(md_driver PRIVATE "-framework AppKit"
            "-framework ApplicationServices" "-framework ScreenCaptureKit"
            "-framework CoreMedia" "-framework CoreVideo" "-framework Carbon")
    elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux")
        find_package(PkgConfig REQUIRED)
        pkg_check_modules(MD_ATSPI REQUIRED atspi-2)
        pkg_check_modules(MD_LINUX REQUIRED IMPORTED_TARGET gio-2.0 json-glib-1.0
            xcb xcb-res xcb-composite xcb-keysyms)
        add_library(md_driver SHARED platform/linux/driver.c platform/linux/x11.c)
        set_target_properties(md_driver PROPERTIES OUTPUT_NAME md_linux)
        target_compile_features(md_driver PRIVATE c_std_11)
        target_include_directories(md_driver PUBLIC include PRIVATE ${MD_ATSPI_INCLUDE_DIRS})
        target_link_options(md_driver PRIVATE "LINKER:-z,defs")
        target_link_libraries(md_driver PRIVATE PkgConfig::MD_LINUX)
    else()
        message(FATAL_ERROR "No native adapter here. Set MAKO_CU_ADAPTER=OFF.")
    endif()
    add_library(Mako::adapter ALIAS md_driver)
    add_library(Koku::adapter ALIAS md_driver)
endif()

add_library(mako_graphics STATIC graphics/diff.cpp graphics/automatic.cpp)
add_library(Mako::graphics ALIAS mako_graphics)
add_library(Koku::graphics ALIAS mako_graphics)
target_compile_features(mako_graphics PUBLIC cxx_std_20)
target_include_directories(mako_graphics PUBLIC graphics)

# Compile and link for the target without running hardware or capture code.
function(koku_probe result file source)
    set(dir "${CMAKE_CURRENT_BINARY_DIR}/CMakeFiles/koku-${result}")
    file(WRITE "${dir}/${file}" "${source}")
    try_compile(koku_probe_ok "${dir}" "${dir}/${file}" ${ARGN} OUTPUT_VARIABLE log)
    set(${result} "${koku_probe_ok}" PARENT_SCOPE)
    if(NOT koku_probe_ok)
        file(WRITE "${dir}/error.log" "${log}")
        message(STATUS "Koku ${result} probe failed. See ${dir}/error.log")
    endif()
    unset(koku_probe_ok CACHE)
endfunction()

set(metal OFF)
if(CMAKE_SYSTEM_NAME STREQUAL "Darwin" AND NOT MAKO_CU_METAL STREQUAL OFF
        AND NOT CMAKE_OSX_DEPLOYMENT_TARGET VERSION_LESS 14.4)
    include(CheckLanguage)
    if(CMAKE_OBJCXX_COMPILER MATCHES "NOTFOUND$")
        unset(CMAKE_OBJCXX_COMPILER CACHE)
    endif()
    check_language(OBJCXX)
    if(EXISTS "${CMAKE_OBJCXX_COMPILER}")
        enable_language(OBJCXX)
        set(metal_frameworks "-framework Metal" "-framework AppKit"
            "-framework CoreMedia" "-framework CoreVideo" "-framework CoreGraphics"
            "-framework ScreenCaptureKit" "-framework QuartzCore")
        koku_probe(metal main.mm [[
            #import <Metal/Metal.h>
            #import <ScreenCaptureKit/ScreenCaptureKit.h>
            #include <span>
            int main() {
                auto config = [SCStreamConfiguration new];
                config.includeChildWindows = NO;
                return MTLCreateSystemDefaultDevice() == nil;
            }
        ]] OBJCXX_STANDARD 20 OBJCXX_STANDARD_REQUIRED ON
            COMPILE_DEFINITIONS -fobjc-arc LINK_LIBRARIES ${metal_frameworks})
    endif()
endif()
if(metal)
    target_compile_definitions(mako_graphics PUBLIC KOKU_HAS_METAL=1)
    target_sources(mako_graphics PRIVATE graphics/metal.mm graphics/metal_surface.mm
        graphics/window_stream.mm)
    set_target_properties(mako_graphics PROPERTIES OBJCXX_STANDARD 20 OBJCXX_STANDARD_REQUIRED ON)
    target_compile_options(mako_graphics PRIVATE $<$<COMPILE_LANGUAGE:OBJCXX>:-fobjc-arc>)
    target_link_libraries(mako_graphics PRIVATE ${metal_frameworks})
elseif(MAKO_CU_METAL STREQUAL ON)
    message(FATAL_ERROR "MAKO_CU_METAL requires macOS 14.4+, Objective-C++20 with ARC and a Metal/ScreenCaptureKit SDK")
endif()

function(koku_shader name file)
    set(header "${CMAKE_CURRENT_BINARY_DIR}/${name}_spv.h")
    set(shader "${CMAKE_CURRENT_SOURCE_DIR}/graphics/vulkan/${file}.comp")
    # Check the actual compiler and flags, including when a cached SDK has moved.
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${shader}" "${MD_GLSLANG}")
    file(REMOVE "${header}.tmp")
    execute_process(COMMAND "${MD_GLSLANG}" -V --target-env vulkan1.0 --vn "${name}_spv"
        -o "${header}.tmp" "${shader}" RESULT_VARIABLE status OUTPUT_VARIABLE output ERROR_VARIABLE error)
    set(code "")
    if(status STREQUAL "0" AND EXISTS "${header}.tmp")
        file(READ "${header}.tmp" code)
    endif()
    if(code MATCHES "${name}_spv")
        file(CONFIGURE OUTPUT "${header}" CONTENT "${code}" @ONLY)
    else()
        message(STATUS "Koku shader ${file} failed (${status}) ${output}${error}")
        set(vulkan OFF PARENT_SCOPE)
    endif()
    file(REMOVE "${header}.tmp")
endfunction()

set(vulkan OFF)
set(stream OFF)
if((WIN32 OR CMAKE_SYSTEM_NAME STREQUAL "Linux") AND NOT MAKO_CU_VULKAN STREQUAL OFF)
    if(NOT EXISTS "${MD_VK_INCLUDE}/vulkan/vulkan_core.h")
        unset(MD_VK_INCLUDE CACHE)
    endif()
    if(NOT EXISTS "${MD_GLSLANG}")
        unset(MD_GLSLANG CACHE)
    endif()
    find_path(MD_VK_INCLUDE vulkan/vulkan_core.h HINTS "$ENV{VULKAN_SDK}/Include" "$ENV{VULKAN_SDK}/include")
    find_program(MD_GLSLANG NAMES glslangValidator glslang HINTS "$ENV{VULKAN_SDK}/Bin" "$ENV{VULKAN_SDK}/bin")
    if(MD_VK_INCLUDE AND MD_GLSLANG)
        if(WIN32)
            set(vk_libs d3d11 dxgi)
        else()
            set(vk_libs ${CMAKE_DL_LIBS})
        endif()
        koku_probe(vulkan main.cpp [[
            #ifdef _WIN32
            #include <windows.h>
            #include <d3d11.h>
            #include <dxgi1_2.h>
            #include <wrl/client.h>
            #define VK_USE_PLATFORM_WIN32_KHR
            #include <vulkan/vulkan.h>
            constexpr auto texture = VK_EXTERNAL_MEMORY_HANDLE_TYPE_D3D11_TEXTURE_BIT;
            #else
            #include <vulkan/vulkan_core.h>
            #endif
            int main() { return VK_API_VERSION_1_0 == 0; }
        ]] CXX_STANDARD 20 CMAKE_FLAGS "-DINCLUDE_DIRECTORIES:STRING=${MD_VK_INCLUDE}"
            LINK_LIBRARIES ${vk_libs})
        if(vulkan)
            koku_shader(tiles diff)
            if(WIN32)
                koku_shader(surface surface)
            endif()
        endif()
    endif()
endif()
if(vulkan)
    target_compile_definitions(mako_graphics PUBLIC KOKU_HAS_VULKAN=1)
    target_include_directories(mako_graphics PRIVATE "${MD_VK_INCLUDE}" "${CMAKE_CURRENT_BINARY_DIR}")
    target_sources(mako_graphics PRIVATE graphics/vulkan/diff.cpp)
    target_link_libraries(mako_graphics PRIVATE ${vk_libs})
    if(WIN32)
        target_sources(mako_graphics PRIVATE graphics/vulkan/surface.cpp)
    endif()
elseif(MAKO_CU_VULKAN STREQUAL ON)
    message(FATAL_ERROR "MAKO_CU_VULKAN requires Windows or Linux, Vulkan headers and a working glslangValidator or glslang (also D3D11 on Windows)")
endif()

if(vulkan AND NOT MAKO_CU_STREAM STREQUAL OFF)
    if(WIN32)
        set(wgc_libs windowsapp ole32 user32 gdi32 dwmapi)
        koku_probe(stream main.cpp [[
            #include <windows.h>
            #include <d3d11.h>
            #include <winrt/Windows.Foundation.h>
            #include <winrt/Windows.Graphics.Capture.h>
            #include <winrt/Windows.Graphics.DirectX.Direct3D11.h>
            #include <windows.graphics.capture.interop.h>
            #include <windows.graphics.directx.direct3d11.interop.h>
            int main() {
                winrt::Windows::Graphics::Capture::GraphicsCaptureSession session{nullptr};
                session.IsCursorCaptureEnabled(false);
            }
        ]] CXX_STANDARD 20 LINK_LIBRARIES ${wgc_libs})
        if(stream)
            target_sources(mako_graphics PRIVATE graphics/windows-stream/stream.cpp)
            target_link_libraries(mako_graphics PRIVATE ${wgc_libs})
        endif()
    else()
        find_package(PkgConfig QUIET)
        if(PkgConfig_FOUND)
            # Recheck pkg-config even when the module names have not changed.
            unset(MD_X11_FOUND CACHE)
            pkg_check_modules(MD_X11 QUIET IMPORTED_TARGET xcb xcb-composite xcb-damage)
            if(MD_X11_FOUND)
                koku_probe(stream main.cpp [[
                    #include <xcb/composite.h>
                    #include <xcb/damage.h>
                    int main() {
                        xcb_damage_query_version(nullptr, 1, 1);
                        xcb_composite_query_version(nullptr, 0, 4);
                    }
                ]] CXX_STANDARD 20 LINK_LIBRARIES PkgConfig::MD_X11)
            endif()
            if(stream)
                target_sources(mako_graphics PRIVATE graphics/linux/window.cpp)
                target_link_libraries(mako_graphics PUBLIC PkgConfig::MD_X11)
            endif()
        endif()
    endif()
endif()
if(MAKO_CU_STREAM STREQUAL ON AND NOT stream)
    message(FATAL_ERROR "MAKO_CU_STREAM requires MAKO_CU_VULKAN and XCB composite/damage or Windows Graphics Capture with C++/WinRT")
endif()
message(STATUS "Koku graphics: CPU, Metal=${metal}, Vulkan=${vulkan}, X11/WGC=${stream}")

option(MAKO_CU_CALC "Build cooperative Linux LibreOffice access" OFF)
option(KOKU_CALC_HEADLESS "Build private Linux Calc jobs with UNO" OFF)
if(MAKO_CU_CALC OR KOKU_CALC_HEADLESS)
    add_subdirectory(components/calc)
endif()
if(MAKO_CU_CALC)
    add_library(Mako::calc ALIAS mako_calc)
    add_library(Koku::calc ALIAS mako_calc)
endif()

option(MAKO_CU_RESPONSES "Enable the offline Responses proposal adapter" OFF)
if(MAKO_CU_RESPONSES)
    find_package(simdjson 4.6.4 CONFIG REQUIRED)
    add_library(mako_responses INTERFACE)
    add_library(Mako::responses ALIAS mako_responses)
    add_library(Koku::responses ALIAS mako_responses)
    target_compile_features(mako_responses INTERFACE cxx_std_20)
    target_include_directories(mako_responses INTERFACE components)
    target_link_libraries(mako_responses INTERFACE simdjson::simdjson)
endif()

option(KOKU_HARNESS "Enable host-bound read-only CLI and stdio MCP helpers" OFF)
if(KOKU_HARNESS)
    find_package(simdjson 4.6.4 CONFIG REQUIRED)
    add_library(koku_harness INTERFACE)
    add_library(Koku::harness ALIAS koku_harness)
    target_compile_features(koku_harness INTERFACE cxx_std_20)
    target_include_directories(koku_harness INTERFACE harness)
    target_link_libraries(koku_harness INTERFACE simdjson::simdjson)
endif()

option(KOKU_BROWSER "Enable cooperative WebDriver form checks" OFF)
if(KOKU_BROWSER)
    add_subdirectory(components/browser)
endif()
