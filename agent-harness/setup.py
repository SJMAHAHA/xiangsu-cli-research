from setuptools import find_namespace_packages, setup

setup(
    name="cli-anything-xiangsu",
    version="0.1.0",
    description="Offline research CLI for user-owned Xiangsu project files",
    packages=find_namespace_packages(include=["cli_anything.*"]),
    python_requires=">=3.10",
    install_requires=["click>=8.0"],
    extras_require={"dev": ["pytest>=8.0"]},
    entry_points={
        "console_scripts": [
            "cli-anything-xiangsu=cli_anything.xiangsu.xiangsu_cli:cli",
        ],
    },
    package_data={"cli_anything.xiangsu": ["skills/*.md"]},
)
