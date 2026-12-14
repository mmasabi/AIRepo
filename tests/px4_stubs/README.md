Minimal stand-ins for the PX4 headers that generated modules include, so the
test suite can compile generated C++ with `g++ -fsyntax-only` without a PX4
checkout. They mirror PX4's declarations (names, field names, signatures) but
contain no behaviour. A real PX4 build remains the final check.
