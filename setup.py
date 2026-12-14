"""Setup script for crud-forge."""

from pathlib import Path

from setuptools import find_packages, setup

readme = Path(__file__).parent / "README.md"
long_description = readme.read_text(encoding="utf-8") if readme.exists() else ""

setup(
    name="crud-forge",
    version="0.1.0",
    author="OpenClaw",
    description="Generate a complete FastAPI CRUD API from SQLAlchemy models",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/KyleBuildsAI/crud-forge-public",
    packages=find_packages(exclude=["tests", "tests.*"]),
    package_data={
        "": ["templates/*.j2"],
    },
    include_package_data=True,
    python_requires=">=3.10",
    install_requires=[
        "sqlalchemy>=2.0,<3.0",
        "fastapi>=0.100,<1.0",
        "pydantic>=2.0,<3.0",
        "jinja2>=3.1,<4.0",
        "typer>=0.9,<1.0",
        "uvicorn>=0.23",
    ],
    extras_require={
        "format": ["black>=23.0"],
        "dev": [
            "black>=23.0",
            "pytest>=7.0",
            "httpx>=0.24",
        ],
    },
    entry_points={
        "console_scripts": [
            "crud-forge=crud_forge.cli:app",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Framework :: FastAPI",
        "Topic :: Software Development :: Code Generators",
    ],
)
