cmake_minimum_required(VERSION 3.24)
project(runtime_startup_component LANGUAGES C CXX RC)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS ON)
set(CMAKE_C_STANDARD 17)
add_compile_definitions(
  GESHER USE_MINGW WIN32_LEAN_AND_MEAN NOMINMAX NOGDI _USE_MATH_DEFINES
  __STDC_FORMAT_MACROS __STDC_CONSTANT_MACROS __STDC_LIMIT_MACROS
  _WIN32_WINNT=0x0A00 WINVER=0x0A00 _FILE_OFFSET_BITS=64
  _POSIX_THREAD_SAFE_FUNCTIONS)
add_compile_options(-mno-ms-bitfields -fno-exceptions
  $<$<COMPILE_LANGUAGE:CXX>:-fsized-deallocation>)
add_link_options(-static -s)
add_subdirectory("${GESHER_SOURCE}/compat/usb_storage" usb_storage)
# The normal POSIX directory supplies this include path before the Binder target.
include_directories(BEFORE "${GESHER_SOURCE}/compat/posix/include")
set(_uapi "${AOSP_DIR}/bionic/libc/kernel/uapi")
include("${GESHER_BINDER_RECIPE}")
set_target_properties(binder_protected_admission_test PROPERTIES
  RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
