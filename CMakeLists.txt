cmake_minimum_required(VERSION 3.16)
project(framebudget_profiler LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_library(framebudget INTERFACE)
target_include_directories(framebudget INTERFACE ${CMAKE_CURRENT_SOURCE_DIR}/include)

add_executable(game_loop_demo examples/game_loop_demo.cpp)
target_link_libraries(game_loop_demo PRIVATE framebudget)
