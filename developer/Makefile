# NOVA: self-contained PC simulator, macOS or Linux.
CC ?= cc
CFLAGS ?= -O2 -g
PYTHON ?= python3
SOURCES = host/sim.c host/nm_mock.c $(addprefix src/,gfx.c menu.c pages.c feat.c library.c rolls.c looks.c assets.c lut3d.c cube.c opengate.c ui.c can.c filmdb.c lutc.c g9menu.c s9menu.c i18n.c playback.c photo_note.c)
HEADERS = $(wildcard src/*.h src/*.inc host/*.inc)
COMMON = -std=gnu11 -DCUBE_HOST -Wno-pointer-to-int-cast -Wno-unused-parameter -Wno-comment -Wno-misleading-indentation
.PHONY: all test check run sanitize clean arm-check arm-build arm-test
all: out/sim out/fixture.bin
out:
	mkdir -p out
out/sim: $(SOURCES) $(HEADERS) | out
	$(CC) $(COMMON) $(CFLAGS) $(SOURCES) -o $@
out/fixture.bin: out/sim
	./out/sim --fixture $@
check:
	$(CC) -std=c99 -pedantic -Wall -Wextra -Werror -DCUBE_HOST -fsyntax-only src/rolls.c src/library.c
	$(CC) -ffreestanding -DNOVA_FW=12 -Wno-int-to-pointer-cast -fsyntax-only src/rolls.c src/library.c
	$(CC) -ffreestanding -DNOVA_FW=13 -fsyntax-only src/rolls.c src/library.c
out/test-cube: host/test_cube.c src/cube.c $(HEADERS) | out
	$(CC) $(COMMON) $(CFLAGS) $< -o $@
out/test-utf8: host/test_utf8.c src/utf8.h | out
	$(CC) $(COMMON) $(CFLAGS) $< -o $@
out/test-language: host/test_language.c src/i18n.c $(HEADERS) | out
	$(CC) -std=c11 $(CFLAGS) $< -o $@
out/test-lease: host/test_lease.c src/lease.inc src/ramdiag.h src/plat.h | out
	$(CC) $(COMMON) $(CFLAGS) $< -o $@
test: all check test-reader out/test-cube out/test-utf8 out/test-lease out/test-language
	./out/test-language
	./out/test-lease
	./out/test-utf8
	./out/test-cube
	$(PYTHON) host/test_card.py
	$(PYTHON) host/test_saves.py
	$(PYTHON) host/test_lab.py
	$(PYTHON) host/test_desk.py
	$(PYTHON) host/test_regressions.py
	$(PYTHON) host/test_recipes.py
	$(PYTHON) host/test_library.py
	$(PYTHON) host/test_shooting.py
	$(PYTHON) host/test_stream_timing.py
arm-check:
	$(PYTHON) host/arm_check.py
arm-build:
	$(PYTHON) host/arm_check.py --build-only
arm-test:
	$(PYTHON) host/arm_check.py --run
run: all
	$(PYTHON) host/desk.py
sanitize: all
	$(CC) -std=c11 -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all host/test_language.c -o out/language-asan
	./out/language-asan
	$(CC) $(COMMON) -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all host/test_utf8.c -o out/utf8-asan
	./out/utf8-asan
	$(CC) $(COMMON) -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all host/test_cube.c -o out/cube-asan
	./out/cube-asan
	$(CC) $(COMMON) -O1 -g -fsanitize=address -fno-omit-frame-pointer $(if $(filter Linux,$(shell uname)),-no-pie) $(SOURCES) -o out/sim-asan
	LAB_BIN=out/sim-asan ASAN_OPTIONS=detect_leaks=0 $(PYTHON) host/test_lab.py
	LAB_BIN=out/sim-asan ASAN_OPTIONS=detect_leaks=0 $(PYTHON) host/test_regressions.py
	LAB_BIN=out/sim-asan ASAN_OPTIONS=detect_leaks=0 $(PYTHON) host/test_recipes.py
	LAB_BIN=out/sim-asan ASAN_OPTIONS=detect_leaks=0 $(PYTHON) host/test_library.py
	LAB_BIN=out/sim-asan ASAN_OPTIONS=detect_leaks=0 $(PYTHON) host/test_shooting.py
	LAB_BIN=out/sim-asan ASAN_OPTIONS=detect_leaks=0 $(PYTHON) host/test_card.py
	LAB_BIN=out/sim-asan ASAN_OPTIONS=detect_leaks=0 $(PYTHON) host/test_saves.py
clean:
	rm -f out/test-language out/language-asan
	rm -f out/test-lease
	rm -f out/ram-sim out/ram-asan out/ram-arm.elf out/ram-arm.bin out/ram-arm.sym
	rm -f out/test-cube out/cube-asan
	rm -f out/reader-12 out/reader-13 out/reader-12.o out/reader-13.o out/reader-src/rolls.c out/reader-src/gx80_state.h
	rm -f out/sim out/sim-asan out/fixture.bin out/arm-lab.elf out/arm-lab.bin out/arm-lab.sym

# Entirely local ARM simulator. None of the camera files is linked.
.PHONY: unicorn run-arm
ARM_FLAGS = --target=armv7a-none-eabi -mcpu=cortex-a7 -mthumb -mfloat-abi=soft -ffreestanding -fno-builtin -nostdlib -ffunction-sections -fdata-sections -O2 -DNOVA_LAB_ARM
out/arm-lab.elf: $(SOURCES) $(HEADERS) host/arm_lab.ld | out
	clang $(COMMON) $(ARM_FLAGS) -fuse-ld=lld -Wl,-T,host/arm_lab.ld,--gc-sections,-u,lab_input,-u,lab_render,-u,lab_report $(SOURCES) -o $@
out/arm-lab.bin: out/arm-lab.elf
	llvm-objcopy -O binary $< $@
	llvm-nm --defined-only $< >out/arm-lab.sym
unicorn: out/arm-lab.bin out/fixture.bin
	NOVA_TEST_ARM=1 $(PYTHON) host/test_card.py
	NOVA_TEST_ARM=1 $(PYTHON) host/test_saves.py
	$(PYTHON) host/unicorn_lab.py --test
	NOVA_TEST_ARM=1 $(PYTHON) host/test_regressions.py
	NOVA_TEST_ARM=1 $(PYTHON) host/test_desk.py
	NOVA_TEST_ARM=1 $(PYTHON) host/test_recipes.py
	NOVA_TEST_ARM=1 $(PYTHON) host/test_library.py
	NOVA_TEST_ARM=1 $(PYTHON) host/test_shooting.py
run-arm: out/arm-lab.bin out/fixture.bin
	$(PYTHON) host/desk.py --arm

# Isolate the opt-in profile, including the simulated pool, from the normal menu.
.PHONY: ram-test ram-unicorn ram-sanitize
out/ram-sim: $(SOURCES) $(HEADERS) | out
	$(CC) $(COMMON) $(CFLAGS) -DNOVA_RAM $(SOURCES) -o $@
out/ram-arm.elf: $(SOURCES) $(HEADERS) host/arm_lab.ld | out
	clang $(COMMON) $(ARM_FLAGS) -DNOVA_RAM -fuse-ld=lld -Wl,-T,host/arm_lab.ld,--gc-sections,-u,lab_input,-u,lab_render,-u,lab_report,-u,lab_ram $(SOURCES) -o $@
out/ram-arm.bin: out/ram-arm.elf
	llvm-objcopy -O binary $< $@
	llvm-nm --defined-only $< >out/ram-arm.sym
ram-test: out/ram-sim out/fixture.bin
	$(PYTHON) host/test_ram.py
ram-unicorn: out/ram-arm.bin out/fixture.bin
	NOVA_TEST_ARM=1 $(PYTHON) host/test_ram.py
ram-sanitize: out/fixture.bin
	$(CC) $(COMMON) -DNOVA_RAM -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all $(SOURCES) -o out/ram-asan
	LAB_RAM_BIN=out/ram-asan $(PYTHON) host/test_ram.py

# Exercise the non-CUBE_HOST reader in isolation, using only synthetic inputs.
# A local copy of rolls.c takes its state API from host/reader. All other
# modules use the ordinary host build. These targets are native test programs.
READER_COMMON = $(filter-out src/rolls.c,$(SOURCES)) host/reader/fixtures.c
out/reader-src/rolls.c: src/rolls.c host/reader/gx80_state.h | out
	mkdir -p out/reader-src
	cp host/reader/gx80_state.h out/reader-src/
	cp $< $@
out/reader-%.o: out/reader-src/rolls.c $(HEADERS)
	$(CC) -std=gnu11 $(CFLAGS) -Isrc -DNOVA_TEST_READER -DNOVA_FW=$* -c $< -o $@
out/reader-%: out/reader-%.o $(READER_COMMON) $(HEADERS)
	$(CC) $(COMMON) $(CFLAGS) $(READER_COMMON) $< -o $@
.PHONY: test-reader
test-reader: out/fixture.bin out/reader-12 out/reader-13
	$(PYTHON) host/test_reader.py
