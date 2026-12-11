# Skills

Each skill is a folder with a `SKILL.md` file. A skill holds a procedure and the lessons of real
integrations. **Every instruction that Claude follows is in the skill.** A skill reads data from the Vlitz
MCP: the game's records, its builds and the rows of a check. Only `vlitz-setup` writes, and only to the game's
Development environment. It never tells Claude to fetch a guide and follow
it, because such text can change after a review.
