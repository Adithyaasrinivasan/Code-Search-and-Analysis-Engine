class Example {
    public int calculateTotal(int[] values) {
        int total = 0;
        for (int value : values) {
            if (value > 0) total += value;
        }
        return total;
    }
    public void run() { calculateTotal(new int[]{1, 2}); }
    private int unusedHelper() { return 42; }
}
