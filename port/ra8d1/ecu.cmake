# ecu.cmake - Ajoute le firmware de l'ECU (dépôt ECU_Chauffage) au projet RASC
# du RA8D1. À inclure à la fin du CMakeLists.txt généré par RASC :
#     set(ECU_ROOT "D:/5-SW/ECU_Chauffage")
#     include(${ECU_ROOT}/port/ra8d1/ecu.cmake)
# et remplacer le contenu de src/new_thread0_entry.c du projet par celui de
# port/ra8d1/new_thread0_entry_projet.c (appel de ecu_main_thread).

if(NOT DEFINED ECU_ROOT)
    set(ECU_ROOT "${CMAKE_CURRENT_LIST_DIR}/../..")
endif()

file(GLOB ECU_APP_SRC ${ECU_ROOT}/src/app/*.c)
file(GLOB ECU_CFG_SRC ${ECU_ROOT}/cfg/*.c)
set(ECU_SRC
    ${ECU_APP_SRC}
    ${ECU_CFG_SRC}
    ${ECU_ROOT}/src/com/modbus.c
    ${ECU_ROOT}/src/hal/iobus/aes_cmac.c
    ${ECU_ROOT}/src/hal/iobus/iobus.c
    ${ECU_ROOT}/src/hal/iobus/iobus_fallback.c
    ${ECU_ROOT}/src/hal/iobus/iobus_proto.c
    ${ECU_ROOT}/src/hal/iobus/io_hal_iobus.c
    ${ECU_ROOT}/port/ra8d1/iobus_port_ra8d1.c
    ${ECU_ROOT}/port/ra8d1/modbus_rtu_ra8d1.c
    ${ECU_ROOT}/port/ra8d1/hal_platform_ra8d1.c
    ${ECU_ROOT}/port/ra8d1/callbacks_ra8d1.c
    ${ECU_ROOT}/port/ra8d1/usb_descriptor_ra8d1.c
    ${ECU_ROOT}/port/ra8d1/ecu_start_ra8d1.c)

target_sources(${PROJECT_NAME}.elf PRIVATE ${ECU_SRC})
target_include_directories(${PROJECT_NAME}.elf PRIVATE
    ${ECU_ROOT}/src ${ECU_ROOT}/src/app ${ECU_ROOT}/src/com ${ECU_ROOT}/src/hal
    ${ECU_ROOT}/src/hal/iobus ${ECU_ROOT}/cfg ${ECU_ROOT}/port/ra8d1)
