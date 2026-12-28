cmake_minimum_required(VERSION 3.20)
project(koku_intel_check LANGUAGES CXX)
set(KOKU_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../../.." CACHE PATH "Koku source or extracted SDK")
set(graphics "${KOKU_ROOT}/graphics")
set(vk "${graphics}/vulkan")
find_path(headers vulkan/vulkan_core.h HINTS "$ENV{VULKAN_SDK}/Include" REQUIRED)
find_program(compiler NAMES glslangValidator glslang HINTS "$ENV{VULKAN_SDK}/Bin" REQUIRED)

# Observe the actual SDK selection. A second loader instance could enumerate differently.
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${vk}/diff.cpp")
file(READ "${vk}/diff.cpp" code)
function(hook site replacement)
    string(FIND "${code}" "${site}" first)
    string(FIND "${code}" "${site}" last REVERSE)
    if(first LESS 0 OR NOT first EQUAL last)
        message(FATAL_ERROR "Review SDK instrumentation near ${site}")
    endif()
    string(REPLACE "${site}" "${replacement}" patched "${code}")
    set(code "${patched}" PARENT_SCOPE)
endfunction()
hook("!= VK_SUCCESS || !count)" "!= VK_SUCCESS) return false;
        if (!count) audit::enumerated = true;
        if (!count)")
hook("devices.resize(count);" "devices.resize(count);
        audit::inventory(devices, GetPhysicalDeviceProperties);")
hook("if (allocate(buffers[i], length, storage, local | host, coherent))"
     "if (!audit::force_stage && allocate(buffers[i], length, storage, local | host, coherent))")
hook("prepare(i)) return true;" "prepare(i)) {
                            audit::selected(props, staged);
                            return true;
                        }")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/observed.inc" "${code}")

set(shader "${CMAKE_CURRENT_BINARY_DIR}/tiles_spv.h")
add_custom_command(OUTPUT "${shader}"
    COMMAND "${compiler}" -V --target-env vulkan1.0 --vn tiles_spv -o "${shader}" "${vk}/diff.comp"
    DEPENDS "${vk}/diff.comp" VERBATIM)
add_executable(intel_check check.cpp "${graphics}/diff.cpp" "${shader}")
target_compile_features(intel_check PRIVATE cxx_std_20)
target_include_directories(intel_check PRIVATE "${headers}" "${vk}" "${CMAKE_CURRENT_BINARY_DIR}")
target_link_libraries(intel_check PRIVATE ${CMAKE_DL_LIBS})
