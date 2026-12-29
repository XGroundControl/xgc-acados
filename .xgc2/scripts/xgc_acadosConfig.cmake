if(DEFINED _XGC_ACADOS_CONFIG_INCLUDED)
  return()
endif()
set(_XGC_ACADOS_CONFIG_INCLUDED TRUE)

set(XGC_ACADOS_ROOT "/opt/xgc/acados")
set(XGC_ACADOS_IDENTITY_FILE "${XGC_ACADOS_ROOT}/acados.lock")
set(XGC_ACADOS_SOURCE_DIR "${XGC_ACADOS_ROOT}")
set(XGC_ACADOS_INSTALL_DIR "${XGC_ACADOS_ROOT}")
set(XGC_ACADOS_INSTALL_PREFIX "${XGC_ACADOS_ROOT}")

set(XGC_ACADOS_INCLUDE_DIRS
  "${XGC_ACADOS_ROOT}/include"
  "${XGC_ACADOS_ROOT}/include/blasfeo/include"
  "${XGC_ACADOS_ROOT}/include/hpipm/include")

set(XGC_ACADOS_LIBRARY_DIR "${XGC_ACADOS_ROOT}/lib")
set(XGC_ACADOS_LIBRARY_DIRS "${XGC_ACADOS_LIBRARY_DIR}")
set(XGC_ACADOS_LIBRARIES
  "${XGC_ACADOS_LIBRARY_DIR}/libacados.so"
  "${XGC_ACADOS_LIBRARY_DIR}/libblasfeo.so"
  "${XGC_ACADOS_LIBRARY_DIR}/libhpipm.so"
  "${XGC_ACADOS_LIBRARY_DIR}/libqpOASES_e.so"
  "${XGC_ACADOS_LIBRARY_DIR}/libosqp.so"
  "${XGC_ACADOS_LIBRARY_DIR}/libqdldl.so")

set(XGC_ACADOS_RUNTIME_LIBRARY_DIRS "${XGC_ACADOS_LIBRARY_DIR}")
set(XGC_ACADOS_COMPILE_DEFINITIONS ACADOS_WITH_OSQP ACADOS_WITH_QPOASES)

foreach(_xgc_acados_input IN ITEMS XGC_ACADOS_IDENTITY_FILE)
  if(NOT EXISTS "${${_xgc_acados_input}}")
    message(FATAL_ERROR "xgc-acados required input is missing: ${_xgc_acados_input}=${${_xgc_acados_input}}")
  endif()
endforeach()
foreach(_xgc_acados_include IN LISTS XGC_ACADOS_INCLUDE_DIRS)
  if(NOT EXISTS "${_xgc_acados_include}")
    message(FATAL_ERROR "xgc-acados include path is missing: ${_xgc_acados_include}")
  endif()
endforeach()
foreach(_xgc_acados_library IN LISTS XGC_ACADOS_LIBRARIES)
  if(NOT EXISTS "${_xgc_acados_library}")
    message(FATAL_ERROR "xgc-acados library is missing: ${_xgc_acados_library}")
  endif()
endforeach()

if(NOT TARGET xgc_acados::acados)
  add_library(xgc_acados::acados INTERFACE IMPORTED)
  set_target_properties(xgc_acados::acados PROPERTIES
    INTERFACE_INCLUDE_DIRECTORIES "${XGC_ACADOS_INCLUDE_DIRS}"
    INTERFACE_LINK_LIBRARIES "${XGC_ACADOS_LIBRARIES}"
    INTERFACE_COMPILE_DEFINITIONS "${XGC_ACADOS_COMPILE_DEFINITIONS}")
endif()

macro(xgc_acados_require)
  foreach(_xgc_acados_input IN ITEMS XGC_ACADOS_IDENTITY_FILE)
    if(NOT EXISTS "${${_xgc_acados_input}}")
      message(FATAL_ERROR "xgc-acados required input is missing: ${_xgc_acados_input}=${${_xgc_acados_input}}")
    endif()
  endforeach()
  foreach(_xgc_acados_include IN LISTS XGC_ACADOS_INCLUDE_DIRS)
    if(NOT EXISTS "${_xgc_acados_include}")
      message(FATAL_ERROR "xgc-acados include path is missing: ${_xgc_acados_include}")
    endif()
  endforeach()
  foreach(_xgc_acados_library IN LISTS XGC_ACADOS_LIBRARIES)
    if(NOT EXISTS "${_xgc_acados_library}")
      message(FATAL_ERROR "xgc-acados library is missing: ${_xgc_acados_library}")
    endif()
  endforeach()
  foreach(_xgc_acados_definition IN LISTS XGC_ACADOS_COMPILE_DEFINITIONS)
    add_definitions("-D${_xgc_acados_definition}")
  endforeach()
endmacro()
