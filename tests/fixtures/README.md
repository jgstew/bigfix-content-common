# Test fixtures

Files here are test input, kept byte for byte. CRLF, mixed line endings, a BOM, non-ASCII text, a missing final newline and malformed content are allowed, and are often the point.

pre-commit, `.gitattributes` (`-text`) and `.editorconfig` all leave this directory alone, so nothing rewrites a fixture. Read fixtures as bytes, or with an explicit `encoding` and `newline=""`, so the test sees exactly what is on disk.
