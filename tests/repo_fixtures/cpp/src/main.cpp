#include <array>
#include <numeric>

int main() {
    const std::array<int, 3> values{2, 3, 5};
    return std::accumulate(values.begin(), values.end(), 0) == 10 ? 0 : 1;
}
