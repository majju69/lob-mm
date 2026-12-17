CXX = clang++
CXXFLAGS = -O2 -std=c++20 -Wall -Wextra
HEADERS = $(wildcard cpp/*.hpp)
PROGRAMS = build/extract build/replay build/bench

all: $(PROGRAMS)

build/%: cpp/%.cpp $(HEADERS)
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

test: all
	uv run pytest -q

bench: all
	build/bench data/SPY.itch | tee results/bench.csv

clean:
	rm -rf build

.PHONY: all test bench clean
