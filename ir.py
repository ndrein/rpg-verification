from dataclasses import dataclass, field
from typing import List, Optional, Union


@dataclass(frozen=True)
class SourceLoc:
    file: str = ""
    line: int = 0
    col: int = 0


@dataclass(frozen=True)
class IRCond:
    left: str
    op: str
    right: str


@dataclass(frozen=True)
class IRAssign:
    target: str
    expr: str
    loc: SourceLoc = field(default_factory=SourceLoc)


@dataclass(frozen=True)
class IRRead:
    file: str
    eof: str
    loc: SourceLoc = field(default_factory=SourceLoc)


@dataclass(frozen=True)
class IRChain:
    key: str
    file: str
    not_found_indicator: Optional[str]
    loc: SourceLoc = field(default_factory=SourceLoc)


@dataclass(frozen=True)
class IRWrite:
    file: str
    args: List[str]
    loc: SourceLoc = field(default_factory=SourceLoc)


@dataclass(frozen=True)
class IRNop:
    loc: SourceLoc = field(default_factory=SourceLoc)


@dataclass(frozen=True)
class IRReturn:
    loc: SourceLoc = field(default_factory=SourceLoc)


@dataclass(frozen=True)
class IRIf:
    cond: IRCond
    then_body: List["IRNode"]
    else_body: List["IRNode"]
    loc: SourceLoc = field(default_factory=SourceLoc)


@dataclass(frozen=True)
class IRWhile:
    cond: IRCond
    body: List["IRNode"]
    loc: SourceLoc = field(default_factory=SourceLoc)


IRNode = Union[IRAssign, IRRead, IRChain, IRWrite, IRNop, IRReturn, IRIf, IRWhile]
