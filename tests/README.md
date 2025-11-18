# Testing Guide

This directory contains all test files for the JINDC Backend project using pytest and pytest-django.

## 📁 Structure

```
tests/
├── conftest.py                      # Root fixtures (shared across all tests)
├── content/                         # Content app tests
│   ├── __init__.py
│   ├── conftest.py                  # Content-specific fixtures
│   ├── test_topic_unit.py          # Topic unit tests
│   └── test_topic_integration.py   # Topic integration tests
└── README.md                        # This file
```

## 🚀 Quick Start

### Run All Tests

```bash
pytest
```

### Run Specific Test File

```bash
# Run only topic unit tests
pytest tests/content/test_topic_unit.py

# Run only topic integration tests
pytest tests/content/test_topic_integration.py
```

### Run Specific Test Class

```bash
pytest tests/content/test_topic_unit.py::TestTopicModel
```

### Run Specific Test Function

```bash
pytest tests/content/test_topic_unit.py::TestTopicModel::test_create_topic_with_valid_data
```

## 🏷️ Test Markers

Tests can be run by markers:

```bash
# Run only unit tests (fast)
pytest -m unit

# Run only integration tests
pytest -m integration

# Run smoke tests
pytest -m smoke

# Exclude slow tests
pytest -m "not slow"
```

## 📊 Coverage Reports

### Generate Coverage Report

```bash
pytest --cov=content --cov-report=html
```

View the report:

```bash
open htmlcov/index.html  # macOS
xdg-open htmlcov/index.html  # Linux
start htmlcov/index.html  # Windows
```

### Coverage with Terminal Output

```bash
pytest --cov=content --cov-report=term-missing
```

## 🎯 Test Categories

### Unit Tests (`test_*_unit.py`)

- **Purpose**: Test individual components in isolation
- **Speed**: Fast (no HTTP requests, minimal database)
- **Focus**:
  - Model methods
  - Serializer validation
  - Helper functions
  - Business logic

**Example:** Testing that `_validate_topic()` method rejects parent nodes.

### Integration Tests (`test_*_integration.py`)

- **Purpose**: Test complete API flows end-to-end
- **Speed**: Slower (uses database, HTTP layer)
- **Focus**:
  - API endpoints (GET, POST, PUT, PATCH, DELETE)
  - Request/response cycle
  - Database interactions
  - Error handling

**Example:** POST /api/v1/content/topics/ and verify 201 response.

## 🔧 Configuration

### pytest.ini

Configuration file at project root defines:

- Django settings module
- Test discovery patterns
- Coverage settings
- Default options

### conftest.py Files

**Root conftest.py** (`tests/conftest.py`):

- Shared fixtures for all tests
- API client
- Storage configuration

**App conftest.py** (`tests/content/conftest.py`):

- App-specific fixtures
- Model factories
- Test data builders

## 📝 Writing Tests

### Test Naming Convention

```python
# Unit tests
def test_model_method_does_something():
    """Test that model method does something."""
    pass

# Integration tests
def test_create_topic_with_valid_data():
    """Test POST /topics/ with valid data returns 201."""
    pass
```

### Using Fixtures

```python
@pytest.mark.django_db
def test_example(api_client, topic):
    """Example test using fixtures."""
    url = reverse("topic-detail", kwargs={"pk": topic.id})
    response = api_client.get(url)
    assert response.status_code == 200
```

### Available Fixtures

From `tests/conftest.py`:

- `api_client` - DRF APIClient for making requests
- `use_local_storage` - Override storage to use filesystem

From `tests/content/conftest.py`:

- `topic`, `section`, `folder` - Single instances
- `multiple_topics` - List of 3 topics
- `topic_with_sections` - Topic with 2 sections
- `topic_data`, `section_data`, `folder_data` - Valid data dicts
- `topic_metadata`, `section_metadata` - Metadata instances

## 🐛 Debugging Tests

### Run with Print Statements

```bash
pytest -s  # Don't capture output
```

### Run with Debugging

```bash
pytest --pdb  # Drop into debugger on failure
```

### Increase Verbosity

```bash
pytest -vv  # Very verbose
```

### Show Local Variables on Failure

```bash
pytest -l  # Show locals
```

## ⚡ Performance

### Use Fast Database

Tests use `--nomigrations` by default to skip migrations (faster).

### Reuse Database

Tests use `--reuse-db` to reuse test database between runs.

To recreate database:

```bash
pytest --create-db
```

### Parallel Execution

Install pytest-xdist:

```bash
pip install pytest-xdist
```

Run tests in parallel:

```bash
pytest -n auto  # Auto-detect CPU count
pytest -n 4     # Use 4 workers
```

## 📈 Best Practices

### ✅ DO

- Write descriptive test names
- Use fixtures for setup
- Test both success and failure cases
- Keep tests independent
- Use `@pytest.mark.django_db` for database tests
- Mock external dependencies
- Test edge cases

### ❌ DON'T

- Don't test Django/DRF internals
- Don't make real HTTP requests to external services
- Don't use MinIO in tests (use local storage)
- Don't share state between tests
- Don't test implementation details

## 🔍 Examples

### Unit Test Example

```python
@pytest.mark.django_db
def test_topic_string_representation(topic):
    """Test topic __str__ method."""
    expected = f"Topic - {topic.name_en}"
    assert str(topic) == expected
```

### Integration Test Example

```python
@pytest.mark.django_db
def test_create_topic_with_valid_data(api_client, topic_data):
    """Test POST /topics/ with valid data."""
    url = reverse("topic-list")
    response = api_client.post(url, topic_data, format="json")

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["name_en"] == topic_data["name_en"]
```

## 📚 Resources

- [Pytest Documentation](https://docs.pytest.org/)
- [pytest-django Documentation](https://pytest-django.readthedocs.io/)
- [DRF Testing](https://www.django-rest-framework.org/api-guide/testing/)
- [Django Testing](https://docs.djangoproject.com/en/stable/topics/testing/)

## 🎓 Common Commands Cheat Sheet

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov

# Run specific file
pytest tests/content/test_topic_unit.py

# Run specific test
pytest tests/content/test_topic_unit.py::test_function_name

# Run failed tests from last run
pytest --lf

# Run tests that failed first
pytest --ff

# Stop on first failure
pytest -x

# Show 10 slowest tests
pytest --durations=10

# Generate HTML report
pytest --html=report.html --self-contained-html

# Run with different verbosity
pytest -v   # Verbose
pytest -vv  # Very verbose
pytest -q   # Quiet

# Collect tests without running
pytest --collect-only

# Run tests matching pattern
pytest -k "topic"  # Run tests with "topic" in name
pytest -k "not slow"  # Exclude slow tests
```

## 🚨 CI/CD Integration

### GitHub Actions Example

```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Set up Python
        uses: actions/setup-python@v2
        with:
          python-version: 3.12
      - name: Install dependencies
        run: |
          pip install -r requirements/development.txt
      - name: Run tests
        run: pytest --cov --cov-report=xml
      - name: Upload coverage
        uses: codecov/codecov-action@v2
```

## 📞 Getting Help

If tests fail:

1. Read the error message carefully
2. Check which assertion failed
3. Look at the test name and docstring
4. Review the fixture data being used
5. Run with `-vv` for more details
6. Use `--pdb` to debug interactively

Happy Testing! 🎉
