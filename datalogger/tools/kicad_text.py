"""Read KiCad's text files (.kicad_pcb, .kicad_sch, netlists) and keep each item's place in the text."""
import re

TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()"]+')


class Item(list):
    """One (name value ...) item. text[item.start:item.end] is the item as the file has it."""
    start = end = 0

    def all(self, name):
        return [x for x in self if isinstance(x, Item) and x and x[0] == name]

    def one(self, name):
        found = self.all(name)
        return found[0] if found else None

    def value(self, name, default=None):
        found = self.one(name)
        return found[1] if found and len(found) > 1 else default

    def prop(self, name):
        for p in self.all("property"):
            if p[1] == name:
                return p[2]


def parse(text):
    top = None
    stack = []
    for m in TOKEN.finditer(text):
        t = m.group()
        if t == "(":
            item = Item()
            item.start = m.start()
            if stack:
                stack[-1].append(item)
            stack.append(item)
        elif t == ")":
            item = stack.pop()
            item.end = m.end()
            if not stack:
                top = item
        else:
            if t[0] == '"':
                t = re.sub(r'\\(.)', r'\1', t[1:-1])
            stack[-1].append(t)
    if stack or top is None:
        raise ValueError("the file isn't complete: the brackets don't balance")
    return top


def load(path):
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    return text, parse(text)
