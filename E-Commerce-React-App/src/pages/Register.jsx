
import { useState } from "react";
import api from "../services/api";
import { useNavigate } from "react-router-dom";

export default function Register() {
  // Store user input
  const [user, setUser] = useState({
    name: "",
    email: "",
    password: ""
  });

  // Store success and error messages
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const navigate = useNavigate();

  // Handle input changes
  function handleChange(e) {
    setUser({
      ...user,
      [e.target.name]: e.target.value
    });
  }

  // Handle registration form submission
  async function handleSubmit(e) {
    e.preventDefault();

    setMessage("");
    setError("");
    setSaving(true);

    try {
      // Send registration details to FastAPI backend
      await api.post("/auth/register", user);

      setMessage("Account created successfully!");

      // Clear form fields
      setUser({
        name: "",
        email: "",
        password: ""
      });

      // Navigate to login after successful registration
      navigate("/login", {
        state: { message: "Registration successful. Please login." }
      });

    } catch (err) {
      const detail = err.response?.data?.detail;

      if (Array.isArray(detail)) {
        setError(detail.map((item) => item.msg).join(" "));
      } else {
        setError(
          typeof detail === "string"
            ? detail
            : "Registration failed. Please try again."
        );
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="auth-container">
      <div className="auth-card">

        <h1>Create an account</h1>

        <form onSubmit={handleSubmit}>

          {/* Name field */}
          <label>
            Name
            <input
              type="text"
              name="name"
              placeholder="Enter your name"
              value={user.name}
              onChange={handleChange}
              autoComplete="name"
              required
              minLength={2}
            />
          </label>

          {/* Email field */}
          <label>
            Email
            <input
              type="email"
              name="email"
              placeholder="Enter your email"
              value={user.email}
              onChange={handleChange}
              autoComplete="email"
              required
            />
          </label>

          {/* Password field */}
          <label>
            Password
            <input
              type="password"
              name="password"
              placeholder="Enter your password"
              value={user.password}
              onChange={handleChange}
              autoComplete="new-password"
              required
              minLength={8}
            />
          </label>

          {/* Register button */}
          <button
            type="submit"
            className="submit-btn"
            disabled={saving}
          >
            {saving ? "Registering..." : "Register"}
          </button>

        </form>

        {/* Success and error messages */}
        {message && <p role="status">{message}</p>}
        {error && <p role="alert">{error}</p>}

      </div>
    </div>
  );
}
