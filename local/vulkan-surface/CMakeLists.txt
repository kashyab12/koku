cmake_minimum_required(VERSION 3.20)
project(surface_check LANGUAGES CXX)
if(NOT WIN32)
    message(FATAL_ERROR "The D3D11 interop fixture requires Windows")
endif()
find_path(VK_INCLUDE vulkan/vulkan.h HINTS "$ENV{VULKAN_SDK}/Include" REQUIRED)
find_program(GLSLANG NAMES glslangValidator glslang HINTS "$ENV{VULKAN_SDK}/Bin" REQUIRED)
set(graphics "${CMAKE_CURRENT_SOURCE_DIR}/../../graphics")
function(shader name file)
    set(header "${CMAKE_CURRENT_BINARY_DIR}/${name}_spv.h")
    add_custom_command(OUTPUT "${header}"
        COMMAND "${GLSLANG}" -V --target-env vulkan1.0 --vn "${name}_spv"
                -o "${header}" "${graphics}/vulkan/${file}.comp"
        DEPENDS "${graphics}/vulkan/${file}.comp" VERBATIM)
    target_sources(surface_check PRIVATE "${header}")
endfunction()
add_executable(surface_check check.cpp "${graphics}/diff.cpp"
    "${graphics}/vulkan/diff.cpp" "${graphics}/vulkan/surface.cpp")
target_compile_features(surface_check PRIVATE cxx_std_20)
target_include_directories(surface_check PRIVATE "${VK_INCLUDE}" "${CMAKE_CURRENT_BINARY_DIR}")
target_link_libraries(surface_check PRIVATE d3d11 dxgi)
shader(tiles diff)
shader(surface surface)
