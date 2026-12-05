"""Compare hard logic, hard logic plus arithmetic, and all hard tasks."""
from logic_order import main

if __name__ == "__main__":
    for start in (63000,64000,65000):
        main(str(start),start,arithmetic=True)
