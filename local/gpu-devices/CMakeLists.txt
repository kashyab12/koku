cmake_minimum_required(VERSION 3.20)
project(gpu_devices LANGUAGES CXX)
set(g "${CMAKE_CURRENT_SOURCE_DIR}/../../graphics")
set(b "${CMAKE_CURRENT_BINARY_DIR}")
find_path(VK_INCLUDE vulkan/vulkan.h HINTS "$ENV{VULKAN_SDK}/Include" REQUIRED)
function(shader target name source)
    set(out "${b}/${name}_spv.h")
    if(SHADER_DIR)
        configure_file("${SHADER_DIR}/${name}_spv.h" "${out}" COPYONLY)
    else()
        find_program(GLSLANG NAMES glslangValidator glslang HINTS "$ENV{VULKAN_SDK}/Bin" REQUIRED)
        add_custom_command(OUTPUT "${out}" COMMAND "${GLSLANG}" -V --target-env vulkan1.0
            --vn ${name}_spv -o "${out}" "${g}/vulkan/${source}.comp"
            DEPENDS "${g}/vulkan/${source}.comp" VERBATIM)
    endif()
    target_sources(${target} PRIVATE "${out}")
    target_compile_features(${target} PRIVATE cxx_std_20)
    target_include_directories(${target} PRIVATE "${b}" "${VK_INCLUDE}" "${g}/vulkan")
endfunction()

# Observe the actual creation argument without adding any public driver hooks.
function(inject needle snippet)
    string(FIND "${src}" "${needle}" pos)
    if(pos LESS 0)
        message(FATAL_ERROR "Audit site missing: ${needle}")
    endif()
    string(REPLACE "${needle}" "${snippet}" updated "${src}")
    set(src "${updated}" PARENT_SCOPE)
endfunction()
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${g}/vulkan/diff.cpp")
file(READ "${g}/vulkan/diff.cpp" src)
inject("for (auto kind :" [=[
        audit::inventory(devices, GetPhysicalDeviceProperties);
        for (auto kind :]=])
inject("if (CreateDevice(gpu," [=[
                    audit::selected(gpu, GetPhysicalDeviceProperties);
                    if (CreateDevice(gpu,]=])
file(WRITE "${b}/observed.inc" "${src}")
add_executable(gpu_check check.cpp "${g}/diff.cpp")
shader(gpu_check tiles diff)
target_link_libraries(gpu_check PRIVATE ${CMAKE_DL_LIBS})
enable_testing()
foreach(v nvidia intel)
    add_test(NAME ${v} COMMAND gpu_check ${v})
    set_tests_properties(${v} PROPERTIES SKIP_RETURN_CODE 77 TIMEOUT 60)
endforeach()
option(AMD_ROUTER "Test the private Windows router fixture" OFF)
if(AMD_ROUTER)
    set(fixture "${CMAKE_CURRENT_SOURCE_DIR}/../windows-stream/check.cpp")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${fixture}" "${g}/vulkan/surface.cpp")
    file(READ "${fixture}" src)
    include(windows.cmake)
    file(WRITE "${b}/fixture.cpp" "${src}")
    file(READ "${g}/vulkan/surface.cpp" src)
    inject("if (CreateDevice(gpu," [=[
                if (props.properties.vendorID != 0x1002 ||
                    (props.properties.deviceType != VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU &&
                     props.properties.deviceType != VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU)) return false;
                if (CreateDevice(gpu,]=])
    file(WRITE "${b}/surface.cpp" "${src}")
    add_executable(amd_router "${b}/fixture.cpp" "${b}/surface.cpp"
        "${g}/windows-stream/stream.cpp" "${g}/diff.cpp")
    shader(amd_router surface surface)
    target_include_directories(amd_router PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/../windows-stream")
    target_link_libraries(amd_router PRIVATE d3d11 dxgi windowsapp ole32 user32 gdi32 dwmapi psapi)
endif()
