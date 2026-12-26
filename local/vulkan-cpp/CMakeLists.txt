cmake_minimum_required(VERSION 3.20)
project(tile_check LANGUAGES CXX)
find_path(VK_INCLUDE vulkan/vulkan_core.h HINTS "$ENV{VULKAN_SDK}/Include" REQUIRED)
find_program(GLSLANG NAMES glslangValidator glslang HINTS "$ENV{VULKAN_SDK}/Bin" REQUIRED)
set(graphics "${CMAKE_CURRENT_SOURCE_DIR}/../../graphics")
set(header "${CMAKE_CURRENT_BINARY_DIR}/tiles_spv.h")
add_custom_command(OUTPUT "${header}"
    COMMAND "${GLSLANG}" -V --target-env vulkan1.0 --vn tiles_spv
            -o "${header}" "${graphics}/vulkan/diff.comp"
    DEPENDS "${graphics}/vulkan/diff.comp" VERBATIM)
add_executable(tile_check check.cpp "${graphics}/diff.cpp" "${graphics}/vulkan/diff.cpp" "${header}")
target_compile_features(tile_check PRIVATE cxx_std_20)
target_include_directories(tile_check PRIVATE "${VK_INCLUDE}" "${CMAKE_CURRENT_BINARY_DIR}")
if(WIN32)
    target_link_libraries(tile_check PRIVATE psapi)
else()
    target_link_libraries(tile_check PRIVATE ${CMAKE_DL_LIBS})
endif()
