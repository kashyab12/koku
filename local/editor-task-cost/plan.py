"""A block exercises all six arm permutations on fresh desktops."""
import sys

APPS = ("featherpad", "pluma")
ARMS = ("cua", "mako", "client")
ORDERS = (27, 64, 38, 93, 52, 15)


def plan(mode="measure"):
    cua, stock, client = ARMS
    orders = ((cua, stock, client), (client, stock, cua),
              (stock, cua, client), (stock, client, cua),
              (cua, client, stock), (client, cua, stock))
    if mode == "probe":
        for number in ORDERS[:3]:
            yield 0, number, "pluma", "probe"
        return
    if mode != "measure":
        raise ValueError("expected measure or probe")
    for block in range(1, 5):
        for number, order in zip(ORDERS, orders):
            for app in APPS:
                for arm in order:
                    yield block, number, app, arm


if __name__ == "__main__":
    for trial in plan(sys.argv[1]):
        print(*trial)
