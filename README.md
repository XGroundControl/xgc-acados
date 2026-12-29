# acados native SDK

Builds the acados v0.6.0 C/C++ libraries, headers and CMake package for Ubuntu
18.04, 20.04, 22.04 and 24.04 on amd64 and arm64.

## Use the SDK

With the XGroundControl APT repository configured, run

~~~sh
sudo apt update
sudo apt install xgc-acados
~~~

A CMake consumer can link the imported target directly:

~~~cmake
find_package(xgc_acados REQUIRED CONFIG)
target_link_libraries(my_solver PRIVATE xgc_acados::acados)
~~~

Alternatively, CMake consumers can use the exported variables and validation macro:

~~~cmake
find_package(xgc_acados REQUIRED CONFIG)
xgc_acados_require()
target_include_directories(my_solver PRIVATE ${XGC_ACADOS_INCLUDE_DIRS})
target_link_libraries(my_solver PRIVATE ${XGC_ACADOS_LIBRARIES})
~~~

The SDK provides native solver interfaces. Code generation requires a
separate toolchain. Existing generated applications can link to the shared
libraries without a Python installation.

## Source and notices

The build checks each upstream commit and tree against its recorded pin.
Run the build from a clean checkout on the target platform, with a C/C++
compiler, CMake, Eigen headers, Python 3, Git, tar and Debian packaging tools.

~~~sh
python3 .xgc2/scripts/fetch_native.py third_party/acados --network
SOURCE_DATE_EPOCH=$(git log -1 --format=%ct) ./.xgc2/scripts/build_deb.sh
~~~

See [NOTICE](NOTICE) and [LICENSE](LICENSE) for the packaging terms.
Component licenses and the OSQP notice are installed under
/opt/xgc/acados/legal-notices/native. The qpOASES shared library can be
rebuilt from its corresponding source. See
/opt/xgc/acados/corresponding-source/qpoases/BUILD.md for the procedure.
