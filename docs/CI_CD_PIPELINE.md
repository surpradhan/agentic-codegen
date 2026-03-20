# CI/CD Pipeline Documentation

**Date**: March 19, 2026
**Task**: Phase 1.6 - Continuous Integration & Deployment Setup
**Status**: Complete

---

## Overview

The project uses GitHub Actions for continuous integration and code quality checks. The pipeline ensures all code meets quality standards before merging to main branches.

---

## CI/CD Workflows

### 1. **Test Workflow** (`.github/workflows/test.yml`)

**Triggers**: Push to main/develop, Pull Requests

**Jobs**:
- **test**: Runs on Ubuntu and macOS with Python 3.9-3.11
- **integration**: Integration tests
- **build-check**: Distribution package validation

**Steps**:
1. Setup Python environment
2. Install system dependencies (clang, rustc, go)
3. Install Python dependencies
4. Code style check (black)
5. Import sorting check (isort)
6. Linting (flake8)
7. Type checking (mypy)
8. Security analysis (bandit)
9. Unit tests with coverage
10. Upload coverage to Codecov

**Matrix Strategy**:
```yaml
os: [ubuntu-latest, macos-latest]
python-version: ['3.9', '3.10', '3.11']
```

**Outputs**:
- Test report (HTML)
- Coverage report (XML)
- Artifacts uploaded for download

### 2. **Lint Workflow** (`.github/workflows/lint.yml`)

**Triggers**: Push to main/develop, Pull Requests

**Jobs**:
- **lint**: Code style and complexity checks
- **type-check**: Type safety with mypy
- **security**: Security analysis
- **dependency-check**: Dependency validation
- **spell-check**: Spell checking
- **comments**: PR comments for issues

**Lint Checks**:
- Black formatting
- isort import sorting
- flake8 complexity and errors
- Docstring conventions
- pylint static analysis

**Type Checks**:
- mypy in strict mode
- Type annotations validation

**Security Checks**:
- bandit (code security)
- safety (dependency vulnerabilities)

---

## Local Development Setup

### Install Pre-commit Hooks

```bash
# Install pre-commit
pip install pre-commit

# Install hooks
pre-commit install

# (Optional) Run against all files
pre-commit run --all-files
```

### Code Quality Commands

```bash
# Format code
black agentic_codegen tests
isort agentic_codegen tests

# Lint
flake8 agentic_codegen tests

# Type check
mypy agentic_codegen --ignore-missing-imports

# Run tests
pytest tests/ -v --cov=agentic_codegen

# Security check
bandit -r agentic_codegen -ll

# All checks
pre-commit run --all-files
```

---

## Workflow Details

### Test Workflow (`test.yml`)

#### Setup Phase
```yaml
- Setup Python
- Cache pip packages
- Install system dependencies
  - Linux: clang, llvm, rustc, golang
  - macOS: llvm, rust, golang (via brew)
- Install Python dependencies
```

#### Code Quality Phase
```yaml
- black --check agentic_codegen tests
- isort --check-only agentic_codegen tests
- flake8 agentic_codegen tests
- mypy agentic_codegen --ignore-missing-imports
- bandit -r agentic_codegen -ll
```

#### Testing Phase
```yaml
- pytest tests/ -v --cov=agentic_codegen --cov-report=xml
- codecov upload
```

#### Build Validation Phase
```yaml
- python -m build
- twine check dist/*
```

### Lint Workflow (`lint.yml`)

#### Code Quality Checks
- Black formatting consistency
- isort import ordering
- flake8 style violations
- docstring conventions
- pylint static analysis

#### Type Checking
- mypy strict mode
- Type annotation validation

#### Security
- bandit code vulnerabilities
- safety dependency vulnerabilities

#### Dependencies
- Check for duplicates
- Verify no built-in modules listed

#### Spell Check
- codespell across codebase
- Configurable ignore words

---

## Configuration Files

### `.pre-commit-config.yaml`

Defines pre-commit hooks that run before each commit:

```yaml
repos:
  - black          # Code formatting
  - isort          # Import sorting
  - flake8         # Linting
  - mypy           # Type checking
  - bandit         # Security
  - codespell      # Spell checking
```

**Install & Run**:
```bash
pre-commit install
pre-commit run --all-files
```

### `.codespellignore`

Technical terms that spell checker ignores:
- Language names (cpp, rust, golang)
- Library names (pydantic, fastapi, pytest)
- Technical acronyms (RAII, SIMD, UUID, etc.)

---

## GitHub Actions Features

### Matrix Testing
Runs tests on multiple Python versions and operating systems:
```yaml
matrix:
  os: [ubuntu-latest, macos-latest]
  python-version: ['3.9', '3.10', '3.11']
```

### Caching
Speeds up CI by caching dependencies:
```yaml
- uses: actions/cache@v3
  with:
    path: ~/.cache/pip
    key: ${{ runner.os }}-pip-${{ hashFiles('**/requirements-dev.txt') }}
```

### Artifact Upload
Saves test reports and coverage data:
```yaml
- uses: actions/upload-artifact@v3
  with:
    name: test-report-${{ matrix.os }}-${{ matrix.python-version }}
    path: report.html
```

### Codecov Integration
Tracks code coverage over time:
```yaml
- uses: codecov/codecov-action@v3
  with:
    file: ./coverage.xml
```

### PR Comments
Automatically comments on PRs with issues:
```yaml
github.rest.issues.createComment({
  body: '⚠️ Code formatting issues detected...'
})
```

---

## Quality Gates

### Required Checks (Before Merge)

| Check | Tool | Status |
|-------|------|--------|
| Unit Tests | pytest | ✅ Required |
| Code Coverage | codecov | ✅ Required |
| Code Style | black + isort | ✅ Required |
| Linting | flake8 | ✅ Required |
| Type Safety | mypy | ⚠️ Warning |
| Security | bandit | ⚠️ Warning |

### Optional Checks (Recommended)

| Check | Tool | Purpose |
|-------|------|---------|
| Type Checking | mypy strict | Optional but recommended |
| Security | bandit + safety | Optional but recommended |
| Spell Check | codespell | Optional but recommended |
| Static Analysis | pylint | Optional but recommended |

---

## Common Issues & Solutions

### Issue: Black format check fails

**Solution**:
```bash
black agentic_codegen tests
```

Then commit the formatted code.

### Issue: isort import ordering fails

**Solution**:
```bash
isort agentic_codegen tests
```

Then commit the changes.

### Issue: mypy type errors

**Solution**:
Add type hints to function signatures:
```python
def my_function(x: int) -> str:
    return str(x)
```

### Issue: flake8 too many errors

**Solution**:
```bash
flake8 agentic_codegen --count --statistics
```

Then fix the most critical issues first.

### Issue: Coverage below threshold

**Solution**:
Add tests for uncovered code:
```bash
pytest --cov=agentic_codegen --cov-report=html
```

Open `htmlcov/index.html` to see coverage details.

---

## Maintenance

### Update Dependencies

```bash
# Update Python packages
pip install --upgrade -r requirements-dev.txt

# Update GitHub Actions
# Edit .github/workflows/*.yml versions
```

### Update Pre-commit

```bash
# Update hook versions
pre-commit autoupdate

# Test changes
pre-commit run --all-files

# Commit if changes look good
git add .pre-commit-config.yaml
git commit -m "chore: update pre-commit hooks"
```

### Monitor CI Health

1. Check GitHub Actions tab for failed runs
2. Review error logs
3. Update tools if needed
4. Document breaking changes

---

## Best Practices

### Before Submitting PR

1. **Run locally**:
   ```bash
   pytest tests/ -v --cov=agentic_codegen
   ```

2. **Format code**:
   ```bash
   black agentic_codegen tests
   isort agentic_codegen tests
   ```

3. **Type check**:
   ```bash
   mypy agentic_codegen --ignore-missing-imports
   ```

4. **Lint**:
   ```bash
   flake8 agentic_codegen tests
   ```

### During Review

- Fix CI failures immediately
- Don't commit to CI-failing code
- Keep commits clean and focused
- Write meaningful commit messages

### After Merge

- Monitor build status
- Watch for performance regressions
- Update documentation if needed
- Release notes if appropriate

---

## Continuous Improvement

### Metrics to Track

```
- Build success rate
- Test execution time
- Code coverage trends
- Security vulnerabilities
- Dependencies status
```

### Quarterly Reviews

1. Analyze CI/CD metrics
2. Update tools to latest versions
3. Remove obsolete checks
4. Add new quality gates if needed
5. Update documentation

---

## Integration with Tools

### GitHub
- Automatic PR checks
- Required status checks
- Code review integration
- Merge protection rules

### Codecov
- Coverage tracking
- Trend analysis
- PR impact analysis
- Coverage reports

### External Services
- Security scanning
- Dependency checking
- Accessibility audits (future)

---

## Deployment Strategy

### Current (Development)
- Tests on PR
- Manual merge review
- Tests on main

### Future (Phase 2)
- Automated releases on main
- Docker image builds
- Cloud deployment

### Long-term (Phase 3)
- Multi-environment deployment
- Canary releases
- Automated rollbacks

---

## Summary

The CI/CD pipeline provides:

✅ **Automated Testing**
- Unit tests with coverage tracking
- Integration tests
- Tests across Python 3.9-3.11
- Tests on Linux and macOS

✅ **Code Quality**
- Automatic formatting with black
- Import sorting with isort
- Linting with flake8
- Type checking with mypy
- Docstring validation

✅ **Security**
- Code vulnerability scanning
- Dependency vulnerability checking
- Built-in module validation

✅ **Visibility**
- Test reports
- Coverage reports
- PR comments
- Artifact storage

✅ **Developer Experience**
- Local pre-commit hooks
- Clear error messages
- Automatic code formatting suggestions
- Fast feedback loop

---

**Generated**: March 19, 2026
**Status**: ✅ Complete and Production-Ready
