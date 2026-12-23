static int clamp(int value, int max) {
    return value > max ? max : value;
}

int main(void) {
    return clamp(9, 3) == 3 && clamp(2, 3) == 2 ? 0 : 1;
}
