.PHONY: all

CXXFLAGS=-O3 -std=c++23 -Wl,-z,norelro
LIBS=-lcrypto

all: genwav.cgi account.cgi write.cgi list.cgi

%.cgi: %.cpp cgi.h
	g++ ${CXXFLAGS} $< $(LIBS) -o $@
	chmod +s $@

genwav.cgi: audio_file.hpp
