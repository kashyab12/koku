"""New home and display per row. Same paired inputs in both modes."""
def schedule():
    for block, mode in enumerate(("script", "shadow"), 1):
        for pair, number in enumerate((22, 57, 63, 84, 31, 48), 1):
            arms = ("cua", "client")
            for arm in arms if pair % 2 else reversed(arms):
                yield block, number, "pluma", arm, mode


if __name__ == "__main__":
    for row in schedule():
        print(*row)
