# ECU chaufferie - build PC (simulation + tests unitaires)
# Usage : make                  -> simulateurs et tests
#         make run              -> simulation 14 jours du site Transvaal (E/S directes)
#         make run SITE=demo
#         make runbus SITE=demo -> même simulation à travers le bus CAN FD et
#                                  des modules d'E/S simulés
#         make io SITE=demo     -> liste des points d'E/S du site
#         make cablage SITE=demo-> plan des modules et plan de câblage
#         make runbox / cablagebox SITE=demo -> idem pour le coffret intégré
#                                  (E/S de base + modules d'extension)
#         make test             -> tests unitaires (E/S directes, bus, frontal UI-8)

ifeq ($(origin CC),default)
CC      := gcc
endif
CFLAGS  ?= -std=c99 -O2 -Wall -Wextra -Wshadow -Wconversion -Wno-sign-conversion
INC     := -Isrc -Isrc/hal -Isrc/hal/iobus -Isrc/iomod -Isrc/drivers -Isrc/app -Isrc/com -Icfg -Isim
LDLIBS  := -lm
SITE    ?= transvaal

CORE_SRC := $(wildcard src/app/*.c) src/com/modbus.c $(wildcard cfg/*.c) sim/hal_sim_common.c
BUS_SRC  := $(wildcard src/hal/iobus/*.c) src/iomod/iomod.c sim/canfd_sim.c
DIRECT   := sim/hal_sim.c
SIM_SRC  := sim/plant.c sim/sim_sites.c sim/main_sim.c
HDRS     := $(wildcard src/*.h src/*/*.h src/*/*/*.h cfg/*.h sim/*.h)

ifeq ($(OS),Windows_NT)
EXE := .exe
endif

BUILD    := build
SIM      := $(BUILD)/ecu_sim$(EXE)
SIM_BUS  := $(BUILD)/ecu_sim_bus$(EXE)
TEST     := $(BUILD)/ecu_test$(EXE)
TEST_BUS := $(BUILD)/ecu_test_bus$(EXE)
TEST_UI8 := $(BUILD)/ecu_test_ui8$(EXE)

.PHONY: all run runbus runbox io cablage cablagebox test clean

all: $(SIM) $(SIM_BUS) $(TEST) $(TEST_BUS) $(TEST_UI8)

$(BUILD):
	mkdir -p $(BUILD)

$(SIM): $(CORE_SRC) $(DIRECT) $(SIM_SRC) $(HDRS) | $(BUILD)
	$(CC) $(CFLAGS) $(INC) $(CORE_SRC) $(DIRECT) $(SIM_SRC) -o $@ $(LDLIBS)

$(SIM_BUS): $(CORE_SRC) $(BUS_SRC) $(SIM_SRC) $(HDRS) | $(BUILD)
	$(CC) $(CFLAGS) -DSIM_BUS $(INC) $(CORE_SRC) $(BUS_SRC) $(SIM_SRC) -o $@ $(LDLIBS)

$(TEST): $(CORE_SRC) $(DIRECT) test/test_main.c $(HDRS) | $(BUILD)
	$(CC) $(CFLAGS) $(INC) $(CORE_SRC) $(DIRECT) test/test_main.c -o $@ $(LDLIBS)

$(TEST_BUS): $(CORE_SRC) $(BUS_SRC) test/test_iobus.c $(HDRS) | $(BUILD)
	$(CC) $(CFLAGS) $(INC) $(CORE_SRC) $(BUS_SRC) test/test_iobus.c -o $@ $(LDLIBS)

$(TEST_UI8): $(wildcard src/drivers/*.c) test/test_ui8.c $(HDRS) | $(BUILD)
	$(CC) $(CFLAGS) $(INC) $(wildcard src/drivers/*.c) test/test_ui8.c -o $@ $(LDLIBS)

run: $(SIM)
	$(SIM) $(SITE) $(BUILD)/sim_$(SITE).csv

runbus: $(SIM_BUS)
	$(SIM_BUS) $(SITE) $(BUILD)/sim_bus_$(SITE).csv

io: $(SIM)
	$(SIM) $(SITE) --io

cablage: $(SIM_BUS)
	$(SIM_BUS) $(SITE) --cablage

runbox: $(SIM_BUS)
	$(SIM_BUS) $(SITE) $(BUILD)/sim_box_$(SITE).csv --boitier

cablagebox: $(SIM_BUS)
	$(SIM_BUS) $(SITE) --cablage --boitier

test: $(TEST) $(TEST_BUS) $(TEST_UI8)
	$(TEST)
	$(TEST_BUS)
	$(TEST_UI8)

clean:
	rm -rf $(BUILD)
