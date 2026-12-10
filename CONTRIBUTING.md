# Contributing to CORD-19 Search Engine

Thank you for your interest in contributing to this project! This is an academic project, but we welcome improvements and suggestions.

## Development Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/Hetti219/CORD-19-Search-Engine.git
   cd CORD-19-Search-Engine
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt  # For development tools
   ```

4. **Download the dataset**
   ```bash
   cd data/raw
   wget https://ai2-semanticscholar-cord-19.s3-us-west-2.amazonaws.com/2022-06-02/metadata.csv
   cd ../..
   ```

5. **Build the search index**
   ```bash
   python src/preprocessor.py
   python src/indexer.py
   ```

## Code Quality Standards

This project uses automated CI/CD checks. Before submitting a pull request:

### 1. Code Formatting
```bash
# Check formatting
black --check --line-length=120 src/ tests/

# Auto-format code
black --line-length=120 src/ tests/
```

CI reports formatting as a **warning** rather than failing the build, so this
is advisory until the code base has been formatted.

### 2. Linting
```bash
# Run flake8
flake8 src/ tests/ --max-line-length=120 --max-complexity=10

# Run pylint
pylint src/ --max-line-length=120 --disable=C0103,C0114,C0115,C0116,R0913,R0914,W0718
```

### 3. Import Tests
Ensure all modules can be imported without errors:
```bash
python -c "from src.preprocessor import preprocess_cord19"
python -c "from src.indexer import create_index"
python -c "from src.searcher import CORD19Searcher"
python -c "from src.app import app"
```

### 4. Test Suite
Run the test suite. This is the gate that CI enforces:
```bash
# The whole suite
pytest tests/ -v

# With coverage, the way CI runs it
pytest tests/ --cov=src --cov-report=term-missing --cov-report=xml
```

### 5. Security Check
```bash
pip-audit --requirement requirements.txt --requirement requirements-dev.txt
```

## Submitting Changes

1. **Fork the repository** and create a new branch
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes** following the code quality standards

3. **Test your changes**
   ```bash
   pytest tests/ -v
   ```
   - The suite must pass
   - New behaviour needs a new test
   - A bug fix needs a test that fails without the fix

4. **Commit your changes**
   ```bash
   git add .
   git commit -m "feat: Add your feature description"
   ```

5. **Push to your fork**
   ```bash
   git push origin feature/your-feature-name
   ```

6. **Create a Pull Request** on GitHub

## Commit Message Format

Follow conventional commits:
- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation changes
- `style:` Code style changes (formatting, etc.)
- `refactor:` Code refactoring
- `perf:` Performance improvements
- `test:` Adding tests
- `chore:` Maintenance tasks

## Areas for Contribution

### High Priority
- [ ] Additional unit tests for the report script and the module entry points
- [ ] Performance benchmarking suite
- [ ] Query suggestion/autocomplete
- [ ] Export search results to CSV/JSON

### Medium Priority
- [ ] Author filter (the date-range and journal filters are already implemented)
- [ ] API documentation
- [ ] Search analytics

### Nice to Have
- [ ] Docker containerization
- [ ] Alternative ranking algorithms (TF-IDF, etc.)
- [ ] Search analytics dashboard
- [ ] Multi-language support

## Questions?

For questions or discussions, please open an issue on GitHub.

## Academic Integrity

This is an academic project. If you're a student working on a similar assignment:
- Use this as a **reference** and learning resource
- Do not copy code directly
- Understand the concepts and implement your own solution
- Cite this project if it influenced your work

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
