cmake_minimum_required(VERSION 3.21)
project(koku_browser LANGUAGES CXX)

find_package(nlohmann_json 3.10 REQUIRED)
add_library(koku_browser STATIC browser.cpp)
add_library(Koku::browser ALIAS koku_browser)
target_compile_features(koku_browser PUBLIC cxx_std_20)
target_include_directories(koku_browser PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(koku_browser PUBLIC nlohmann_json::nlohmann_json)
