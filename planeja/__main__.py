import sys


def main() -> int:
    from planeja.ui.app import PlanejaApp

    # --background: aberto pelo login do computador; fica escondido, só para os lembretes.
    args = [a for a in sys.argv if a != "--background"]
    return PlanejaApp(start_hidden="--background" in sys.argv).run(args)


if __name__ == "__main__":
    sys.exit(main())
