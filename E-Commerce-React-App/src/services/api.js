import axios from "axios";

const api = axios.create({
 baseURL: "https://ecom-backend-2arw.onrender.com/"
});

export default api