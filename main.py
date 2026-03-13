import argparse
from pathlib import Path
from urllib.parse import urlparse

from archiver import save_mhtml


def main() -> None:
    parser = argparse.ArgumentParser(description="Archive a newsletter as a self-contained MHTML file.")
    parser.add_argument("url", help="URL to archive")
    parser.add_argument("output", nargs="?", help="Output .mhtml path (default: derived from URL slug)")
    args = parser.parse_args()

    if args.output:
        output = Path(args.output)
    else:
        slug = urlparse(args.url).path.rstrip("/").rsplit("/", 1)[-1] or "archive"
        output = Path(f"{slug}.mhtml")

    save_mhtml(args.url, output)
    print(f"Saved to {output}")


if __name__ == "__main__":
    main()
