import re
import subprocess
import sys
from pathlib import Path

PROJECTS_DIR = Path(r"C:\Projects")
HELPER_DIR = Path(__file__).resolve().parent


def patch_gradle_files() -> int:
    patched_count = 0
    correct_repo = "/".join(["https:/", "repo.papermc.io", "repository", "maven-public"]) + "/"
    bad_repo_pattern = re.compile(
        r"https?://(?:repo\.)?papermc\.io(?:/repo/repository/maven-public/?|/repository/maven-public/?|/?)(?=[\"'])"
    )

    for proj in sorted(PROJECTS_DIR.iterdir()):
        if not proj.is_dir() or not proj.name.startswith("Twilight"):
            continue
        for fname in ("build.gradle", "build.gradle.kts"):
            gfile = proj / fname
            if not gfile.exists():
                continue
            original = gfile.read_text(encoding="utf-8", errors="ignore")
            updated = re.sub(r"JavaLanguageVersion\.of\(\s*25\s*\)", "JavaLanguageVersion.of(21)", original)
            updated = re.sub(r"\bVERSION_25\b", "VERSION_21", updated)
            updated = re.sub(r"\bJavaVersion\.toVersion\(\s*['\"]?25['\"]?\s*\)", "JavaVersion.VERSION_21", updated)
            updated = bad_repo_pattern.sub(correct_repo, updated)
            if updated != original:
                gfile.write_text(updated, encoding="utf-8")
                patched_count += 1
                print(f"[PATCHED] {gfile}")
    return patched_count


def main() -> int:
    print("=== Обновление Java (25 -> 21) и репозитория PaperMC в плагинах Twilight* ===")
    count = patch_gradle_files()
    print(f"Обновлено файлов сборки: {count}")

    build_runner = HELPER_DIR / "run_twilight_build.py"
    if not build_runner.exists():
        print(f"[ERROR] Не найден {build_runner}")
        return 1

    print("\n=== Запуск run_twilight_build.py ===")
    proc = subprocess.run([sys.executable, str(build_runner)], cwd=str(HELPER_DIR))
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
