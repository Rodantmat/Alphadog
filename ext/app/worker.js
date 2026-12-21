import { createHandler } from "./src/router.js";
import { openSql } from "./src/lib/db.js";
import { createMailer } from "./src/auth/mailer.js";

export default {
  async fetch(req, env, ctx) {
    const handler = createHandler({ openSql, fetch: (...a) => fetch(...a), mailer: createMailer(env) });
    return handler(req, env, ctx);
  },
};
