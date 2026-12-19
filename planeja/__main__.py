import sys


def main() -> int:
    from planeja.ui.app import PlanejaApp

    return PlanejaApp().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
