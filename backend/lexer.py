"""Lexical analyzer (scanner) for the SEEK language.

Converts raw SEEK source text into an indentation-aware stream of Token objects.
Handles significant indentation via INDENT/DEDENT tokens, line comments (# ...),
string literals with standard escape sequences, integers, floating-point numbers,
comparison operators, punctuation, keywords, and identifiers.

All lexical errors report exact 1-indexed line and column coordinates.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tokens import KEYWORDS, Token, TokenType


@dataclass(frozen=True)
class Diagnostic:
    """Structured compiler diagnostic shared across lexer, parser, and semantic phases."""

    stage: str          # "lexer" | "parser" | "semantic"
    severity: str       # "error" | "warning"
    code: str
    message: str
    line: int
    column: int
    end_column: int
    hint: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "stage": self.stage,
            "severity": self.severity,
            "code": self.code,
            "message": self.message,
            "line": self.line,
            "column": self.column,
            "end_column": self.end_column,
        }
        if self.hint is not None:
            result["hint"] = self.hint
        return result


class LexerError(Exception):
    """Raised when lexical scanning fails and fail-fast mode is requested."""

    def __init__(self, diagnostic: Diagnostic) -> None:
        super().__init__(
            f"[Line {diagnostic.line}, Col {diagnostic.column}] {diagnostic.message}"
        )
        self.diagnostic = diagnostic


class Lexer:
    """Character-by-character indentation-aware scanner for SEEK."""

    def __init__(self, source: str) -> None:
        # Normalize CRLF / CR line endings to LF while preserving line numbers.
        self.source: str = source.replace("\r\n", "\n").replace("\r", "\n")
        self.length: int = len(self.source)
        self.pos: int = 0
        self.line: int = 1
        self.column: int = 1

        self.tokens: list[Token] = []
        self.errors: list[Diagnostic] = []
        self._indent_stack: list[int] = [0]
        self._at_line_start: bool = True

    def tokenize(self) -> tuple[list[Token], list[Diagnostic]]:
        """Scan the entire source text and return (tokens, lexer_errors)."""
        while not self._is_at_end():
            if self._at_line_start:
                self._handle_line_start()
                if self._is_at_end():
                    break

            ch = self._peek()

            if ch in (" ", "\t"):
                self._advance()
                continue

            if ch == "#":
                self._skip_comment()
                continue

            if ch == "\n":
                self._emit_newline()
                continue

            self._scan_token()

        # Ensure the last logical line terminates with NEWLINE before unwinding indents.
        if self.tokens and self.tokens[-1].type not in (
            TokenType.NEWLINE,
            TokenType.INDENT,
            TokenType.DEDENT,
        ):
            self.tokens.append(
                Token(
                    type=TokenType.NEWLINE,
                    lexeme="\\n",
                    literal=None,
                    line=self.line,
                    column=self.column,
                    end_column=self.column,
                )
            )

        # Unwind all remaining indentation levels cleanly at EOF.
        while len(self._indent_stack) > 1:
            self._indent_stack.pop()
            self.tokens.append(
                Token(
                    type=TokenType.DEDENT,
                    lexeme="",
                    literal=None,
                    line=self.line,
                    column=self.column,
                    end_column=self.column,
                )
            )

        self.tokens.append(
            Token(
                type=TokenType.EOF,
                lexeme="",
                literal=None,
                line=self.line,
                column=self.column,
                end_column=self.column,
            )
        )
        return self.tokens, self.errors

    def _handle_line_start(self) -> None:
        """Process leading indentation on a new line, skipping blank or comment-only lines."""
        while not self._is_at_end():
            indent = 0
            has_tabs = False
            has_spaces = False
            start_col = self.column

            while not self._is_at_end() and self._peek() in (" ", "\t"):
                c = self._advance()
                if c == "\t":
                    has_tabs = True
                    indent += 4
                else:
                    has_spaces = True
                    indent += 1

            # Blank line: consume newline and keep scanning for next non-blank line.
            if self._is_at_end():
                self._at_line_start = False
                return

            if self._peek() == "\n":
                self._advance_newline()
                continue

            # Comment-only line: skip without emitting INDENT/DEDENT.
            if self._peek() == "#":
                self._skip_comment()
                if not self._is_at_end() and self._peek() == "\n":
                    self._advance_newline()
                continue

            if has_tabs and has_spaces:
                self._record_error(
                    code="LEX001",
                    message="Mixed tabs and spaces in indentation.",
                    line=self.line,
                    column=start_col,
                    end_column=self.column,
                    hint="Use consistent spaces (recommended: 4 spaces) for block indentation.",
                )

            current_indent = self._indent_stack[-1]
            if indent > current_indent:
                self._indent_stack.append(indent)
                self.tokens.append(
                    Token(
                        type=TokenType.INDENT,
                        lexeme=" " * indent,
                        literal=indent,
                        line=self.line,
                        column=start_col,
                        end_column=self.column,
                    )
                )
            elif indent < current_indent:
                while len(self._indent_stack) > 1 and indent < self._indent_stack[-1]:
                    self._indent_stack.pop()
                    self.tokens.append(
                        Token(
                            type=TokenType.DEDENT,
                            lexeme="",
                            literal=indent,
                            line=self.line,
                            column=start_col,
                            end_column=self.column,
                        )
                    )
                if indent != self._indent_stack[-1]:
                    self._record_error(
                        code="LEX002",
                        message=f"Inconsistent dedent level ({indent} spaces); does not match any outer block indentation.",
                        line=self.line,
                        column=start_col,
                        end_column=self.column,
                        hint=f"Align indentation with an enclosing block (expected {self._indent_stack[-1]} spaces).",
                    )

            self._at_line_start = False
            return

    def _scan_token(self) -> None:
        """Scan one non-whitespace token starting at the current cursor."""
        start_line = self.line
        start_col = self.column
        ch = self._advance()

        if ch == ":":
            self._add_token(TokenType.COLON, ":", None, start_line, start_col)
        elif ch == ",":
            self._add_token(TokenType.COMMA, ",", None, start_line, start_col)
        elif ch == ".":
            self._add_token(TokenType.DOT, ".", None, start_line, start_col)
        elif ch == "-":
            self._add_token(TokenType.MINUS, "-", None, start_line, start_col)
        elif ch == "+":
            self._add_token(TokenType.PLUS, "+", None, start_line, start_col)
        elif ch == "=":
            if self._match("="):
                self._add_token(TokenType.EQ, "==", None, start_line, start_col)
            else:
                self._add_token(TokenType.EQUALS, "=", None, start_line, start_col)
        elif ch == "!":
            if self._match("="):
                self._add_token(TokenType.NEQ, "!=", None, start_line, start_col)
            else:
                self._record_error(
                    code="LEX003",
                    message="Unexpected character '!'; expected '!='.",
                    line=start_line,
                    column=start_col,
                    end_column=self.column,
                    hint="Use '!=' for inequality comparisons.",
                )
        elif ch == ">":
            if self._match("="):
                self._add_token(TokenType.GTE, ">=", None, start_line, start_col)
            else:
                self._add_token(TokenType.GT, ">", None, start_line, start_col)
        elif ch == "<":
            if self._match("="):
                self._add_token(TokenType.LTE, "<=", None, start_line, start_col)
            else:
                self._add_token(TokenType.LT, "<", None, start_line, start_col)
        elif ch == '"':
            self._scan_string(start_line, start_col)
        elif ch.isdigit():
            self._scan_number(ch, start_line, start_col)
        elif ch.isalpha() or ch == "_":
            self._scan_identifier(ch, start_line, start_col)
        else:
            self._record_error(
                code="LEX004",
                message=f"Unexpected character {ch!r}.",
                line=start_line,
                column=start_col,
                end_column=self.column,
                hint="Remove or quote unrecognized characters.",
            )

    def _scan_string(self, start_line: int, start_col: int) -> None:
        """Scan a double-quoted string literal with escape handling."""
        chars: list[str] = []
        raw_chars: list[str] = ['"']
        escape_map = {
            "n": "\n",
            "t": "\t",
            "r": "\r",
            '"': '"',
            "\\": "\\",
        }

        while not self._is_at_end() and self._peek() != '"':
            c = self._peek()
            if c == "\n":
                self._record_error(
                    code="LEX005",
                    message="Unterminated string literal before end of line.",
                    line=start_line,
                    column=start_col,
                    end_column=self.column,
                    hint='Add a closing double quote (") on the same line.',
                )
                return
            self._advance()
            raw_chars.append(c)
            if c == "\\":
                if self._is_at_end() or self._peek() == "\n":
                    self._record_error(
                        code="LEX005",
                        message="Unterminated escape sequence in string literal.",
                        line=start_line,
                        column=start_col,
                        end_column=self.column,
                    )
                    return
                esc = self._advance()
                raw_chars.append(esc)
                if esc in escape_map:
                    chars.append(escape_map[esc])
                else:
                    self._record_error(
                        code="LEX006",
                        message=f"Invalid escape sequence '\\{esc}' in string literal.",
                        line=self.line,
                        column=self.column - 2,
                        end_column=self.column,
                        hint='Valid escape sequences are \\n, \\t, \\r, \\", and \\\\.',
                    )
                    chars.append(esc)
            else:
                chars.append(c)

        if self._is_at_end():
            self._record_error(
                code="LEX005",
                message="Unterminated string literal at end of file.",
                line=start_line,
                column=start_col,
                end_column=self.column,
                hint='Add a closing double quote (").',
            )
            return

        # Consume closing quote.
        self._advance()
        raw_chars.append('"')
        self._add_token(
            TokenType.STRING,
            "".join(raw_chars),
            "".join(chars),
            start_line,
            start_col,
        )

    def _scan_number(self, first_digit: str, start_line: int, start_col: int) -> None:
        """Scan an integer or floating-point numeric literal."""
        digits = [first_digit]
        is_float = False

        while not self._is_at_end() and self._peek().isdigit():
            digits.append(self._advance())

        if (
            not self._is_at_end()
            and self._peek() == "."
            and self._peek_next().isdigit()
        ):
            is_float = True
            digits.append(self._advance())  # consume '.'
            while not self._is_at_end() and self._peek().isdigit():
                digits.append(self._advance())

        # Detect malformed numbers such as 0.95.1 or 12abc
        if not self._is_at_end() and (self._peek() == "." or self._peek().isalpha() or self._peek() == "_"):
            bad = list(digits)
            while not self._is_at_end() and (
                self._peek().isalnum() or self._peek() in (".", "_")
            ):
                bad.append(self._advance())
            lexeme = "".join(bad)
            self._record_error(
                code="LEX007",
                message=f"Malformed numeric literal {lexeme!r}.",
                line=start_line,
                column=start_col,
                end_column=self.column,
                hint="Separate numbers and units with whitespace (for example, '30 seconds').",
            )
            return

        lexeme = "".join(digits)
        if is_float:
            self._add_token(
                TokenType.FLOAT, lexeme, float(lexeme), start_line, start_col
            )
        else:
            self._add_token(
                TokenType.INTEGER, lexeme, int(lexeme), start_line, start_col
            )

    def _scan_identifier(self, first_char: str, start_line: int, start_col: int) -> None:
        """Scan an identifier or reserved SEEK keyword."""
        chars = [first_char]
        while not self._is_at_end() and (self._peek().isalnum() or self._peek() == "_"):
            chars.append(self._advance())

        lexeme = "".join(chars)
        token_type = KEYWORDS.get(lexeme, TokenType.IDENTIFIER)
        literal: Any = None
        if token_type == TokenType.TRUE:
            literal = True
        elif token_type == TokenType.FALSE:
            literal = False
        elif token_type == TokenType.IDENTIFIER:
            literal = lexeme

        self._add_token(token_type, lexeme, literal, start_line, start_col)

    def _emit_newline(self) -> None:
        """Emit a single NEWLINE token and advance cursor to next line."""
        start_line = self.line
        start_col = self.column
        self._advance_newline()
        if self.tokens and self.tokens[-1].type != TokenType.NEWLINE:
            self.tokens.append(
                Token(
                    type=TokenType.NEWLINE,
                    lexeme="\\n",
                    literal=None,
                    line=start_line,
                    column=start_col,
                    end_column=start_col + 1,
                )
            )
        self._at_line_start = True

    def _skip_comment(self) -> None:
        """Skip everything from '#' until the end of the current line."""
        while not self._is_at_end() and self._peek() != "\n":
            self._advance()

    def _add_token(
        self,
        token_type: TokenType,
        lexeme: str,
        literal: Any,
        start_line: int,
        start_col: int,
    ) -> None:
        self.tokens.append(
            Token(
                type=token_type,
                lexeme=lexeme,
                literal=literal,
                line=start_line,
                column=start_col,
                end_column=self.column,
            )
        )

    def _record_error(
        self,
        code: str,
        message: str,
        line: int,
        column: int,
        end_column: int,
        hint: str | None = None,
    ) -> None:
        self.errors.append(
            Diagnostic(
                stage="lexer",
                severity="error",
                code=code,
                message=message,
                line=line,
                column=column,
                end_column=max(end_column, column + 1),
                hint=hint,
            )
        )

    def _is_at_end(self) -> bool:
        return self.pos >= self.length

    def _peek(self) -> str:
        if self._is_at_end():
            return "\0"
        return self.source[self.pos]

    def _peek_next(self) -> str:
        if self.pos + 1 >= self.length:
            return "\0"
        return self.source[self.pos + 1]

    def _advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        self.column += 1
        return ch

    def _advance_newline(self) -> None:
        self.pos += 1
        self.line += 1
        self.column = 1

    def _match(self, expected: str) -> bool:
        if self._is_at_end() or self.source[self.pos] != expected:
            return False
        self._advance()
        return True
