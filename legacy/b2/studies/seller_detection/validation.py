"""Generate a separate paired market batch with the same short-task configuration."""
from board import run, write, ProcessPoolExecutor

if __name__ == '__main__':
    with ProcessPoolExecutor(6) as ex:
        results = list(ex.map(run, range(18420, 18440)))
    for i, name in enumerate(('validation_orders', 'validation_visible')):
        write(name, [r for result in results for r in result[i]])
