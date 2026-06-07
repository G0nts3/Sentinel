# Contributing to Project Sentinel

## Development Setup

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Setup database
alembic upgrade head

# Seed initial data
python -m app.utils.seed

# Run tests
pytest tests/ -v

# Start development server
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Code Style

### Python
- Use `black` for formatting
- Use `ruff` for linting
- Type hints required

```bash
black app/
ruff check app/
```

### TypeScript/React
- Use ESLint
- Use Prettier (via Vite)
- Strict TypeScript mode

## Testing

### Backend
```bash
pytest tests/unit/ -v
pytest tests/api/ -v
pytest tests/ --cov=app
```

### Frontend
```bash
npm test
npm run type-check
```

## Git Workflow

1. Create feature branch: `git checkout -b feature/your-feature`
2. Make changes
3. Run tests: `pytest`, `npm test`
4. Commit with conventional commits: `git commit -m "feat: add new feature"`
5. Push: `git push origin feature/your-feature`
6. Create Pull Request

## Commit Message Format

```
<type>(<scope>): <subject>

<body>

<footer>
```

Types:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation
- `style`: Code style
- `refactor`: Refactoring
- `test`: Test changes
- `chore`: Build/CI/dependency updates

## Detection Rules

Adding new detection rules:

1. Create rule class in `app/services/detection_engine.py`
2. Extend `DetectionRule` base class
3. Implement `evaluate(event, context)` method
4. Add to `DetectionEngine.rules` list
5. Write tests in `tests/unit/test_detection_engine.py`

Example:
```python
class MyCustomRule(DetectionRule):
    name = "my_custom_rule"
    description = "Detects X suspicious activity"
    severity = DetectionSeverity.HIGH
    
    def evaluate(self, event: LogEvent, context: DetectionContext) -> Optional[DetectionResult]:
        # Your detection logic here
        if condition:
            return DetectionResult(...)
        return None
```

## Reporting Issues

Please use GitHub Issues with:
- Clear title
- Detailed description
- Steps to reproduce
- Expected behavior
- Actual behavior
- Screenshots if applicable

## Questions?

Contact the development team or open a discussion in GitHub Discussions.
