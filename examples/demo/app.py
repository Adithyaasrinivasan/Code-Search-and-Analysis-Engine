from math_utils import calculate_total

class Calculator:
    def run(self, values):
        return calculate_total(values)

if __name__ == '__main__':
    print(Calculator().run([1, 2, -3]))
