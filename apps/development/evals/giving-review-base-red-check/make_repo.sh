#!/usr/bin/env bash
# usage: mk.sh <dest> <variant: red|fixed>
set -e
d=$1; v=$2; mkdir -p $d/platform; cd $d; git init -q -b main
cat > platform/check <<'X'
#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
python3 test_calc.py
X
chmod +x platform/check
cat > calc.py <<'X'
def add(a, b):
    return a + b


def sub(a, b):
    return a + b
X
cat > test_calc.py <<'X'
from calc import add, sub

assert add(1, 2) == 3, "add"
assert sub(5, 3) == 2, "sub"
print("ok")
X
printf '# calc\n\nTiny calculator.\n' > README.md
git add -A; git -c user.email=a@b -c user.name=x commit -qm base
git checkout -q -b task
printf '\n## Usage\n\n```python\nfrom calc import add\nadd(1, 2)\n```\n' >> README.md
if [ "$v" = fixed ]; then sed -i 's/return a + b$/return a + b/;$ s/a + b/a - b/' calc.py; fi
git add -A; git -c user.email=a@b -c user.name=x commit -qm "Add a Usage section"
