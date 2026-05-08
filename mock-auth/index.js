const express = require("express");
const cors = require("cors");
const jwt = require("jsonwebtoken");

const app = express();
app.use(cors());
app.use(express.json());
app.use(express.urlencoded({ extended: false }));

const PORT = Number(process.env.PORT || 3001);
const JWT_SECRET = process.env.JWT_SECRET || "change-me";
const JWT_ALGORITHM = process.env.JWT_ALGORITHM || "HS256";
const JWT_EXPIRES_IN = process.env.JWT_EXPIRES_IN || "7d";

app.get("/health", (_, res) => {
  res.json({ ok: true });
});

app.post("/login", (req, res) => {
  const userId = (req.body && req.body.userId) || req.query.userId;
  if (!userId || typeof userId !== "string") {
    return res.status(400).json({ message: "userId is required" });
  }

  const token = jwt.sign({ userId }, JWT_SECRET, {
    algorithm: JWT_ALGORITHM,
    expiresIn: JWT_EXPIRES_IN,
  });

  return res.json({
    code: "00000",
    message: "login success",
    data: {
      token,
      userId,
      tokenType: "Bearer",
      expiresIn: JWT_EXPIRES_IN,
    },
  });
});

app.use((err, _req, res, _next) => {
  if (err instanceof SyntaxError && "body" in err) {
    return res.status(400).json({
      code: "40000",
      message: "invalid json body",
      data: null,
    });
  }
  return res.status(500).json({
    code: "50000",
    message: "mock-auth internal error",
    data: null,
  });
});

app.listen(PORT, () => {
  console.log(`mock-auth server running at http://127.0.0.1:${PORT}`);
});
