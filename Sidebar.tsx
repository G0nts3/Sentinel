import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User, UserRole
from app.core.security import get_password_hash


@pytest.mark.anyio
async def test_user_registration(client, test_db):
    """Test user registration."""
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "newuser@test.local",
            "username": "newuser",
            "full_name": "New User",
            "password": "SecurePass123!",
            "role": "analyst",
        },
    )
    assert response.status_code == 201
    assert response.json()["email"] == "newuser@test.local"


@pytest.mark.anyio
async def test_user_registration_duplicate_email(client, test_db):
    """Test that duplicate emails are rejected."""
    # First registration
    await client.post(
        "/api/auth/register",
        json={
            "email": "test@test.local",
            "username": "user1",
            "full_name": "User One",
            "password": "SecurePass123!",
            "role": "analyst",
        },
    )

    # Second registration with same email
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "test@test.local",
            "username": "user2",
            "full_name": "User Two",
            "password": "SecurePass123!",
            "role": "analyst",
        },
    )
    assert response.status_code == 400
    assert "already registered" in response.json()["detail"]


@pytest.mark.anyio
async def test_weak_password(client, test_db):
    """Test password strength validation."""
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "test@test.local",
            "username": "testuser",
            "full_name": "Test User",
            "password": "weak",  # Too weak
            "role": "analyst",
        },
    )
    assert response.status_code == 422


@pytest.mark.anyio
async def test_login_success(client, test_db):
    """Test successful login."""
    # Register user
    async with test_db() as session:
        user = User(
            email="test@test.local",
            username="testuser",
            full_name="Test User",
            hashed_password=get_password_hash("SecurePass123!"),
            role=UserRole.ANALYST,
            is_verified=True,
        )
        session.add(user)
        await session.commit()

    # Login
    response = await client.post(
        "/api/auth/login",
        json={"email": "test@test.local", "password": "SecurePass123!"},
    )
    assert response.status_code == 200
    assert "access_token" in response.json()
    assert "refresh_token" in response.json()
    assert response.json()["user"]["email"] == "test@test.local"


@pytest.mark.anyio
async def test_login_invalid_password(client, test_db):
    """Test login with wrong password."""
    # Register user
    async with test_db() as session:
        user = User(
            email="test@test.local",
            username="testuser",
            full_name="Test User",
            hashed_password=get_password_hash("SecurePass123!"),
            role=UserRole.ANALYST,
            is_verified=True,
        )
        session.add(user)
        await session.commit()

    # Login with wrong password
    response = await client.post(
        "/api/auth/login",
        json={"email": "test@test.local", "password": "WrongPassword123!"},
    )
    assert response.status_code == 401
    assert "Incorrect" in response.json()["detail"]


@pytest.mark.anyio
async def test_login_nonexistent_user(client):
    """Test login with non-existent user."""
    response = await client.post(
        "/api/auth/login",
        json={"email": "nonexistent@test.local", "password": "AnyPassword123!"},
    )
    assert response.status_code == 401
