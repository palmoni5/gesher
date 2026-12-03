cmake_minimum_required(VERSION 3.24)
project(filesystem_helper_component LANGUAGES C CXX RC)
if(NOT GESHER_SOURCE)
  message(FATAL_ERROR "Pass the exact checked-out production helper source")
endif()

# The production root's Windows host defaults. Target sources, private
# includes and Win32 libraries come from the verified production recipes.
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS ON)
add_compile_definitions(
  GESHER USE_MINGW WIN32_LEAN_AND_MEAN NOMINMAX NOGDI _USE_MATH_DEFINES
  __STDC_FORMAT_MACROS __STDC_CONSTANT_MACROS __STDC_LIMIT_MACROS
  _WIN32_WINNT=0x0A00 WINVER=0x0A00 _FILE_OFFSET_BITS=64
  _POSIX_THREAD_SAFE_FUNCTIONS)
add_compile_options(-mno-ms-bitfields -fno-exceptions
  $<$<COMPILE_LANGUAGE:CXX>:-fsized-deallocation>)
add_link_options(-static -s)
add_subdirectory("${GESHER_SOURCE}/compat/usb_storage" usb_storage)

# Generated only from the exact guarded production resource target block.
if(NOT GESHER_RESOURCE_RECIPE OR NOT EXISTS "${GESHER_RESOURCE_RECIPE}")
  message(FATAL_ERROR "Pass the verified extracted production resource recipe")
endif()
include("${GESHER_RESOURCE_RECIPE}")
