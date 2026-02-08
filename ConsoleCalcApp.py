#!/usr/bin/env python3
"""
Simple CLI Calculator with Recursive-Descent Parser

Usage:
  Calculate a single expression:
    ./calc.py "2 + 3 * (4 - 1)"

  Or enter interactive REPL mode:
    ./calc.py

Features:
  - Basic arithmetic: +, -, *, /, ^ (exponentiation)
  - Parentheses for grouping
  - Variable assignment and usage: e.g., x = 5, then x * 2

"""
#Brings in the argparse module to parse command‑line arguments.
import argparse
#Imports the sys module, used here to write errors to 
#stderr and to exit with specific status codes.
import sys
#Imports the re (regular expressions) module, which we’ll use to tokenize the input expression.
import re
'''
TOKEN_SPEC list
Defines the kinds of tokens we’ll recognize:

NUMBER: sequences of digits with optional decimal part (e.g. 123, 3.14).

NAME: variable names (start with letter or underscore, then word chars).

OP: single-character operators or parentheses (+, -, *, /, ^, =, (, )).

SKIP: spaces or tabs, which we ignore.

MISMATCH: any other character—if we ever hit this, we’ll error out.
'''
'''
1. ('NUMBER', r'\d+(?:\.\d*)?')
'\d+'

\d matches any digit character (equivalent to [0-9]).

+ means “one or more” of the preceding token.

So \d+ matches sequences like 7, 42, 123456.

(?:\.\d*)?

(?: ... ) defines a non‑capturing group (we don’t need to extract it separately).

Inside, \. matches a literal dot (.). We escape it because in regex . normally means “any character.”

\d* matches zero or more digits—so it allows things like . alone (followed by zero digits) or .0, .123.

The ? immediately following the group makes the entire decimal‑part optional.

Putting it together:

\d+ — the integer part (must be present).

(?:\.\d*)? — optionally, a dot plus zero or more digits.

Matches

Integers: "3", "42".

Decimals with digits after the dot: "3.14", "0.001".

Decimals without digits after the dot: "5.".

2. ('NAME', r'[A-Za-z_]\w*')
[A-Za-z_]

A character class matching any uppercase letter A–Z, lowercase letter a–z, or underscore _.

This ensures that variable names start with a letter or underscore (not a digit).

\w*

\w matches any “word” character: letters, digits, or underscore (equivalent to [A-Za-z0-9_]).

* means “zero or more” of those.

Together, [A-Za-z_]\w* matches typical programming‑language identifiers:

Start with a letter or underscore,

Followed by any number of letters, digits, or underscores.

Matches

"x", "_temp", "var123", "Long_Var_Name".

3. ('OP', r"[+\-*/^=()]")
[...] is a character class matching exactly one of the characters inside.

Inside we have:

Symbol	Meaning
+	Plus operator.
\-	Minus operator. The backslash escapes - so it’s treated literally, not as a range specifier.
*	Multiplication.
/	Division.
^	Exponentiation (in our grammar).
=	Assignment or equality check.
(	Left parenthesis (grouping).
)	Right parenthesis.

Because it’s a single class, it matches any one of those symbols.

4. ('SKIP', r'[ \t]+')
Another character class: [ \t] matches either a space ( ) or a tab (\t).

The + quantifier means one or more consecutive spaces/tabs.

These tokens are recognized so the lexer can ignore them (by continuing without appending to the token list).

5. ('MISMATCH', r'.')
The single dot . (outside of a character class) matches any character except a newline.

This is a catch‑all rule that fires if none of the previous patterns match.

In our lexer, encountering a MISMATCH causes an immediate SyntaxError, signaling an illegal character in the input.

How it all works in concert
When you compile these into one big regex with named groups:

python
Copy
Edit
TOKEN_REGEX = re.compile(
    "(?P<NUMBER>\\d+(?:\\.\\d*)?)|"
    "(?P<NAME>[A-Za-z_]\\w*)|"
    "(?P<OP>[+\\-*/^=()])|"
    "(?P<SKIP>[ \\t]+)|"
    "(?P<MISMATCH>.)"
)
| alternates between the different groups.

?P<NAME> gives each group a name, so when you do mo.lastgroup you know which token type matched.

The regex engine tries each branch in order. Whichever branch matches at the current position wins.

As the lexer iterates finditer, it:

Matches the longest possible token at the current position.

Records its type (via the named group) and value.

Skips whitespace (SKIP) silently.

Errors on any unmatched character (MISMATCH).
'''
# Token specification
TOKEN_SPEC = [
    ('NUMBER',   r'\d+(?:\.\d*)?'),   # Integer or decimal number
    ('NAME',     r'[A-Za-z_]\w*'),      # Variables
    ('OP',       r"[+\-*/^=()]"),      # Operators and parentheses
    ('SKIP',     r'[ \t]+'),            # Skip over spaces and tabs
    ('MISMATCH', r'.'),                  # Any other character
]
'''
TOKEN_REGEX
Builds a single giant regex by joining each (name, pattern) into a named‑group pattern (?P<NAME>…).
Example: (?P<NUMBER>\d+(?:\.\d*)?)|(?P<NAME>[A-Za-z_]\w*)|…
'''
TOKEN_REGEX = re.compile('|'.join(f"(?P<{name}>{pattern})" for name, pattern in TOKEN_SPEC))
'''
class Lexer:
Encapsulates tokenization logic.

__init__(self, text)

self.tokens = []: will store (kind, value) pairs.

for mo in TOKEN_REGEX.finditer(text):: iterate all regex matches in the input string.

kind = mo.lastgroup: which named group matched (e.g. 'NUMBER').

value = mo.group(): the exact text matched.

if kind == 'NUMBER': ...: convert numeric strings into Python int or float.

elif kind == 'SKIP': continue: ignore whitespace.

elif kind == 'MISMATCH':: immediately throw SyntaxError for illegal chars.

self.tokens.append((kind, value)): record valid tokens.

After the loop, append ('EOF', None) as an explicit end‑of‑file token.

self.pos = 0: initialize the current token index.
'''
class Lexer:
    def __init__(self, text):
        self.tokens = []
        for mo in TOKEN_REGEX.finditer(text):
            kind = mo.lastgroup
            value = mo.group()
            if kind == 'NUMBER':
                value = float(value) if '.' in value else int(value)
            elif kind == 'SKIP':
                continue
            elif kind == 'MISMATCH':
                raise SyntaxError(f"Unexpected character {value!r}")
            self.tokens.append((kind, value))
        '''
        peek(self)
        Returns the current token without consuming it.

        next(self)
        Returns the current token and advances self.pos by one.
        '''
        self.tokens.append(('EOF', None))
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos]

    def next(self):
        token = self.tokens[self.pos]
        self.pos += 1
        return token

'''
class Parser:
Implements methods to parse and evaluate expressions according to operator precedence.

__init__(self, lexer, env):

lexer: the Lexer instance providing tokens.

env: a dict for storing variables and their values.
'''
class Parser:
    def __init__(self, lexer, env):
        self.lexer = lexer
        self.env = env
    '''
    parse(self)
    Entry point:
    
    Assignment check: if the first token is a NAME and the following token’s value is '=', consume both, parse the RHS expression, store it in env[name], and return it.
    
    Otherwise, simply parse a normal expression via self.expr().
    '''
    def parse(self):
        # Detect assignment: NAME = expr
        tok_type, tok_val = self.lexer.peek()
        if tok_type == 'NAME':
            # lookahead
            next_tok = self.lexer.tokens[self.lexer.pos + 1]
            if next_tok[1] == '=':
                name = self.lexer.next()[1]
                self.lexer.next()  # consume '='
                value = self.expr()
                self.env[name] = value
                return value
        return self.expr()
    '''
    expr(self)
    Handles addition and subtraction (lowest precedence):

    Parse an initial term.

    Loop while the next token is + or -, consuming it and combining with the next term.
    '''
    def expr(self):
        value = self.term()
        while True:
            tok_type, tok_val = self.lexer.peek()
            if tok_val == '+':
                self.lexer.next()
                value += self.term()
            elif tok_val == '-':
                self.lexer.next()
                value -= self.term()
            else:
                break
        return value
    '''
    term(self)
    Handles multiplication and division (next higher precedence):

    Parse an initial factor.

    Loop while next token is * or /, consuming it and combining with the next factor.

    Division by zero check raises ZeroDivisionError.
    '''
    def term(self):
        value = self.factor()
        while True:
            tok_type, tok_val = self.lexer.peek()
            if tok_val == '*':
                self.lexer.next()
                value *= self.factor()
            elif tok_val == '/':
                self.lexer.next()
                divisor = self.factor()
                if divisor == 0:
                    raise ZeroDivisionError("division by zero")
                value /= divisor
            else:
                break
        return value
    '''
    factor(self)
    Handles the highest‑precedence operations:

    Unary plus/minus: if next token is + or -, consume it and recurse.

    Parentheses: if (, consume it, parse a full expr, ensure the next token is ), then return the grouped value.

    NUMBER: consume and return its numerical value.

    NAME (variable): look up in env; if undefined, raise NameError.

    Anything else is a syntax error.
    '''
    def factor(self):
        tok_type, tok_val = self.lexer.peek()
        if tok_val == '+':
            self.lexer.next()
            return self.factor()
        if tok_val == '-':
            self.lexer.next()
            return -self.factor()
        if tok_val == '(':
            self.lexer.next()
            value = self.expr()
            if self.lexer.next()[1] != ')':
                raise SyntaxError("Expected ')'")
            return value
        if tok_type == 'NUMBER':
            return self.lexer.next()[1]
        if tok_type == 'NAME':
            name = self.lexer.next()[1]
            if name in self.env:
                return self.env[name]
            raise NameError(f"Undefined variable: {name}")
        raise SyntaxError(f"Unexpected token: {tok_type}, {tok_val}")

'''evaluate(text, env)

Creates a Lexer for the input text.

Creates a Parser with that lexer and the environment dict env.

Calls parser.parse() to compute a value.

Confirms we consumed all tokens (next must be EOF), else errors.

Returns the final result.'''
def evaluate(text, env):
    lexer = Lexer(text)
    parser = Parser(lexer, env)
    result = parser.parse()
    if lexer.peek()[0] != 'EOF':
        raise SyntaxError("Unexpected text after expression")
    return result

'''repl(env)
A Read–Eval–Print Loop:

Prompts the user with calc> .

Skips empty lines.

Tries to evaluate the line; if successful, prints the numeric result; on exception, prints Error: ….

Exits cleanly with “Goodbye!” on Ctrl‑D or Ctrl‑C.'''
def repl(env):
    try:
        while True:
            text = input('calc> ')
            if not text.strip():
                continue
            try:
                result = evaluate(text, env)
                print(result)
            except Exception as e:
                print(f"Error: {e}")
    except (EOFError, KeyboardInterrupt):
        print('\nGoodbye!')

'''main()

Uses argparse to accept optional command‑line arguments as the expression (nargs='*' allows zero or more tokens).

If an expression is provided on the command line, it joins the tokens into one string, evaluates once, prints the result, and on error prints to stderr and exits with code 1.

If no expression is provided, it launches the interactive repl.'''
def main():
    parser = argparse.ArgumentParser(description='CLI Calculator')
    parser.add_argument('expression', nargs='*', help='Expression to evaluate')
    args = parser.parse_args()

    env = {}
    if args.expression:
        expr = ' '.join(args.expression)
        try:
            result = evaluate(expr, env)
            print(result)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
    else:
        repl(env)

if __name__ == '__main__':
    main()
'''
Module guard
Ensures main() runs only when the script is executed directly (not when imported as a module).

How it all fits together
Tokenization: Lexer converts your raw string into a list like [('NUMBER', 2), ('OP','+'), ('NUMBER',3), ('EOF',None)].

Parsing & Evaluation: Parser walks through that list according to grammar rules, evaluating as it goes, respecting correct operator precedence and supporting parentheses, unary ops, and variables.

Environment: A Python dict env holds variables you assign with x = …, so you can later use x in expressions.

Modes:

Batch (CLI): python calc.py 2 + 3 * 4

Interactive: run python calc.py with no args, then at calc> prompt you can type many expressions in one session.
'''