test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
