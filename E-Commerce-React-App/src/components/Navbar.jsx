import { Link } from "react-router-dom";
import { useSelector } from "react-redux";

function Navbar({ user, onLogout }) {
  const wishlist = useSelector((state) => state.wishlist);
  const cartCount = useSelector((state) =>
  state.cart.reduce((total, item) => total + item.quantity, 0)
);
  return (
    <nav>
      <Link to="/">Home</Link>
      <Link to="/products">Products</Link>
      {user ? (
        <>
          <span>
            <span style={{color:"red"}}>
              Welcome,{user.name}
            </span>
            </span>
          <Link to="/logout" onClick={onLogout}>
            Logout
          </Link>
        </>
      ) : (
        <>
          <Link to="/register">Register</Link>
          <Link to="/login">Login</Link>
        </>
      )}
      <Link to="/wishlist">Wishlist ({wishlist.length})</Link>
      <Link to="/cart">Cart ({cartCount})</Link>
    </nav>
  );
}

export default Navbar;