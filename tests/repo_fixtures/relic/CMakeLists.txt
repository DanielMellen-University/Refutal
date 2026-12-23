cmake_minimum_required(VERSION 3.20)
project(adapter_relic LANGUAGES NONE)
enable_testing()
find_program(RELIC_EXE NAMES relic
    PATHS "${CMAKE_SOURCE_DIR}/relic/build/Release" "${CMAKE_SOURCE_DIR}/relic/build"
    NO_DEFAULT_PATH REQUIRED)
message(STATUS "Using relic: ${RELIC_EXE}")
add_test(NAME checks_relic COMMAND ${RELIC_EXE} ${CMAKE_CURRENT_SOURCE_DIR}/shell/desktop.relic)
set_tests_properties(checks_relic PROPERTIES PASS_REGULAR_EXPRESSION "Relic fixture ok")
