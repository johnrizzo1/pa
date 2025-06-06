#! /usr/bin/env nix-shell
#! nix-shell -i bash -p newman
# nix-shell -I nixpkgs=https://github.com/NixOS/nixpkgs/archive/refs/tags/25.05.tar.gz

# Run the Postman collection
echo "Running Postman collection tests..."
newman run postman_collection.json --reporters cli,json --reporter-json-export results.json

# Check for test results
if [ $? -eq 0 ]; then
  echo "All tests passed successfully!"
else
  echo "Some tests failed. Check results.json for details."
  exit 1
fi