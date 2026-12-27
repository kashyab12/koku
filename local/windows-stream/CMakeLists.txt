cmake_minimum_required(VERSION 3.20)
project(window_stream LANGUAGES CXX)
if(NOT WIN32)
    message(FATAL_ERROR "Requires Windows and C++/WinRT")
endif()
find_path(VK_INCLUDE vulkan/vulkan.h HINTS "$ENV{VULKAN_SDK}/Include" REQUIRED)
set(graphics "${CMAKE_CURRENT_SOURCE_DIR}/../../graphics")
add_executable(window_stream check.cpp "${graphics}/windows-stream/stream.cpp" "${graphics}/diff.cpp" "${graphics}/vulkan/surface.cpp")
target_compile_features(window_stream PRIVATE cxx_std_20)
target_link_libraries(window_stream PRIVATE d3d11 dxgi windowsapp ole32 user32 gdi32 dwmapi)
set(shader "${CMAKE_CURRENT_BINARY_DIR}/surface_spv.h")
if(PRECOMPILED_HEADER_PATH)
    configure_file("${PRECOMPILED_HEADER_PATH}" "${shader}" COPYONLY)
else()
    find_program(GLSLANG NAMES glslangValidator glslang HINTS "$ENV{VULKAN_SDK}/Bin" REQUIRED)
    add_custom_command(OUTPUT "${shader}"
        COMMAND "${GLSLANG}" -V --target-env vulkan1.0 --vn surface_spv
            -o "${shader}" "${graphics}/vulkan/surface.comp"
        DEPENDS "${graphics}/vulkan/surface.comp" VERBATIM)
endif()
target_sources(window_stream PRIVATE "${shader}")
target_include_directories(window_stream PRIVATE "${CMAKE_CURRENT_BINARY_DIR}" "${VK_INCLUDE}")

# Exercise late cancellation and a failed accelerator without forcing driver loss.
add_executable(window_faults check.cpp faults.cpp "${graphics}/windows-stream/stream.cpp" "${graphics}/diff.cpp")
target_compile_features(window_faults PRIVATE cxx_std_20)
target_compile_definitions(window_faults PRIVATE TEST_SURFACE_FAILURE)
target_link_libraries(window_faults PRIVATE d3d11 dxgi windowsapp ole32 user32 dwmapi)
