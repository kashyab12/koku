cmake_minimum_required(VERSION 3.20)
project(window_check LANGUAGES CXX)
set(graphics "${CMAKE_CURRENT_SOURCE_DIR}/../../graphics")
find_program(GLSLANG glslangValidator REQUIRED)
set(header "${CMAKE_CURRENT_BINARY_DIR}/tiles_spv.h")
add_custom_command(OUTPUT "${header}"
    COMMAND "${GLSLANG}" -V --target-env vulkan1.0 --vn tiles_spv
            -o "${header}" "${graphics}/vulkan/diff.comp"
    DEPENDS "${graphics}/vulkan/diff.comp" VERBATIM)
add_library(common OBJECT check.cpp "${graphics}/linux/window.cpp" "${graphics}/diff.cpp")
add_executable(fault_check failure.cpp)
add_executable(window_check "${graphics}/vulkan/diff.cpp" "${header}")
target_compile_features(common PUBLIC cxx_std_20)
target_compile_options(common PUBLIC -Wall -Wextra -Werror -Wno-missing-field-initializers)
target_include_directories(window_check PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
target_link_libraries(common PUBLIC xcb xcb-composite xcb-damage)
target_link_libraries(window_check PRIVATE common ${CMAKE_DL_LIBS})
target_link_libraries(fault_check PRIVATE common)
