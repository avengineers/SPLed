# SIL tests: the variant's production code runs as a shared library against simulated keys, LED and time.
# pytest drives the library. The results join the unit test results in variant-junit.xml and the reports.
spl_create_component(LONG_NAME "SIL Tests")

# The production sources of the variant without the parts that sil_io.c replaces:
# main.c and os.c run the real-time loop, keyboard_interface.c and console_interface.c use the terminal.
set(_sil_sources ${PROD_SOURCES})
list(FILTER _sil_sources EXCLUDE REGEX "/components/(main|os|keyboard_interface|console_interface)/src/")

add_library(spled_sil SHARED src/sil_io.c ${_sil_sources})
target_include_directories(spled_sil PRIVATE ${target_include_directories__INCLUDES})

# The definitions of the prod build kit, so the library runs the code as it is delivered.
target_compile_definitions(spled_sil PRIVATE
    SPLE_TESTABLE_STATIC=static
    SPLE_TESTABLE_INLINE=inline
    static_scope_file=static
)
set_target_properties(spled_sil PROPERTIES WINDOWS_EXPORT_ALL_SYMBOLS ON)

# pytest collects only the files that python_files names. The project's selftests use test_*.py,
# so they never collect the SIL scenarios, which need the library.
set(_sil_junit_xml ${CMAKE_CURRENT_BINARY_DIR}/junit.xml)
file(GLOB _sil_scenarios CONFIGURE_DEPENDS ${CMAKE_CURRENT_LIST_DIR}/scenarios/*.py)
add_custom_command(
    OUTPUT ${_sil_junit_xml}

    # Run the scenarios, write the JUnit report and return 0 independent of the test result, like the unit tests
    COMMAND ${CMAKE_COMMAND} -E env SPLED_SIL_LIBRARY=$<TARGET_FILE:spled_sil> SPLED_SIL_AUTOCONF_JSON=${AUTOCONF_JSON}
        ${SPL_PYTHON} -m pytest ${CMAKE_CURRENT_LIST_DIR}/scenarios -o python_files=sil_*.py -p no:cacheprovider
        --junitxml=${_sil_junit_xml} || ${CMAKE_COMMAND} -E true
    WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
    DEPENDS spled_sil ${_sil_scenarios}
)
add_custom_target(sil_tests DEPENDS ${_sil_junit_xml})

# The test report makes a testcase need of every scenario, which the test specs in doc/index.md link as results.
# It is an orphan page in the component's docs output dir, which the variant reports include.
file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/docs/sil_test_results.rst ":orphan:

SIL Test Results
================

.. test-report:: SIL Test Results
    :id: TEST_RESULT_SIL
    :file: ${_sil_junit_xml}
")
if(TARGET test_sil_docs)
    add_dependencies(test_sil_docs sil_tests)
endif()

# Merge the SIL results into variant-junit.xml, which the reports target depends on
list(APPEND GLOBAL_COMPONENTS_JUNIT_XML_LIST ${_sil_junit_xml})
set(GLOBAL_COMPONENTS_JUNIT_XML_LIST "${GLOBAL_COMPONENTS_JUNIT_XML_LIST}" PARENT_SCOPE)
