# Build addgrib.so (shared library for the Python wrapper)
#
#   make                  ATOS, Intel classic (icc/ifort)        - default
#   make COMP=intelx      Cray / Intel oneAPI (icx/ifx)
#   make COMP=gnu         gcc/gfortran (e.g. for local tests)
#   make test             self test of snowline.c / snowline_v2.c (C compiler only)
#   make clean
#
# Load the modules first, see README.md
# (ATOS: prgenv/intel, intel/2021.4.0; Cray: PrgEnv-intel, intel-oneapi/2024.1).

SHELL = /bin/sh

COMP ?= intel

ifeq ($(COMP),intel)
  CC     = icc
  FC     = ifort
  CWARN  = -Wall
else ifeq ($(COMP),intelx)
  CC     = icx
  FC     = ifx
  CWARN  = -Wall -Wno-error=implicit-function-declaration
else ifeq ($(COMP),gnu)
  CC     = gcc
  FC     = gfortran
  CWARN  = -Wall
  LIBS   = -lm
else
  $(error unknown COMP=$(COMP), use intel, intelx or gnu)
endif

CFLAGS  = $(CWARN) -fPIC
FFLAGS  = -fPIC
LDFLAGS = -shared -Wl,--allow-multiple-definition

LIB = addgrib.so

OBJECTS = snowline.o snowline_v2.o trigger.o visibility.o make_symbol_and_ww.o symbol_ww.o \
          func_show.o showalter.o VertIntpolLinExtra.o temponheights.o

.PHONY: all clean test

all: $(LIB)

$(LIB): $(OBJECTS)
	$(FC) $(LDFLAGS) -o $@ $(OBJECTS) $(LIBS)

snowline.o: snowline.c
	$(CC) $(CFLAGS) -c $< -o $@

snowline_v2.o: snowline_v2.c snowline.h
	$(CC) $(CFLAGS) -c $< -o $@

# showalter.c is old-style C
showalter.o: showalter.c
	$(CC) -g -std=c89 -fPIC -c $< -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

# func_show: fixed-form source, as in README.md (func_show.f90 is not used)
func_show.o: func_show.f
	$(FC) $(FFLAGS) -c $< -o $@

%.o: %.f90
	$(FC) $(FFLAGS) -c $< -o $@

tests/test_snowline: tests/test_snowline.c snowline.c snowline_v2.c snowline.h
	$(CC) $(CWARN) -o $@ tests/test_snowline.c snowline.c snowline_v2.c -lm

test: tests/test_snowline
	./tests/test_snowline

clean:
	rm -f *.o *.mod $(LIB) tests/test_snowline
