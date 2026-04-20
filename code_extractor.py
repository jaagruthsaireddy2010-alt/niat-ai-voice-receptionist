import os

VALID_EXTENSIONS = (".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".json", ".md", ".env")

DEFAULT_IGNORE_FOLDERS = ["node_modules", ".git", "dist", "build", "__pycache__"]

def read_file(filepath):
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return f.read()
    except:
        return "[Could not read file]"


def extract_file(filepath, output):
    output.append("\n==============================")
    output.append(f"FILE: {filepath}")
    output.append("==============================\n")
    output.append(read_file(filepath))


def extract_folder(folderpath, output, ignore_folders, ignore_files):
    for root, dirs, files in os.walk(folderpath):
        # remove ignored folders
        dirs[:] = [d for d in dirs if d not in ignore_folders]

        for file in files:
            if file in ignore_files:
                continue

            if file.endswith(VALID_EXTENSIONS):
                full_path = os.path.join(root, file)
                extract_file(full_path, output)


def main():
    user_input = input("Enter file or folder path: ").strip()

    if not os.path.exists(user_input):
        print("❌ Path not found")
        return

    print("\nDefault ignored folders:", ", ".join(DEFAULT_IGNORE_FOLDERS))

    custom_ignore_folders = input(
        "Enter extra folders to ignore (comma separated) or press Enter: "
    ).strip()

    custom_ignore_files = input(
        "Enter specific file names to ignore (comma separated) or press Enter: "
    ).strip()

    # process inputs
    ignore_folders = DEFAULT_IGNORE_FOLDERS.copy()
    if custom_ignore_folders:
        ignore_folders.extend([f.strip() for f in custom_ignore_folders.split(",")])

    ignore_files = []
    if custom_ignore_files:
        ignore_files = [f.strip() for f in custom_ignore_files.split(",")]

    output = []

    if os.path.isfile(user_input):
        if os.path.basename(user_input) not in ignore_files:
            extract_file(user_input, output)
    else:
        extract_folder(user_input, output, ignore_folders, ignore_files)

    with open("output_code.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(output))

    print("\n✅ Done! Saved to output_code.txt")


if __name__ == "__main__":
    main()