GUESTS = (("5931", "2684", "7419", "9362"), ("3548", "6827", "1596", "4275"))
ARMS = ("cua", "mako")
KEYS = ["End", "x", "Enter", "y", "Escape"]
STATES = [["first", "intact", "closed"], ["initial", "intact", "closed"],
          ["edited", "intact", "closed"], ["edited", "intact", "memo"],
          ["edited", "intact", "ymemo"], ["edited", "intact", "closed"]]


def schedule(guest):
    for i, seed in enumerate(GUESTS[guest]):
        for arm in ARMS[::(-1)**(guest+i)]:
            yield arm, seed
