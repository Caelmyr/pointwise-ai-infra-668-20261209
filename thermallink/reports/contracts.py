from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Decision:
    pair: tuple
    limit: str
    evaluation: dict
    active_terms: list
    source_complete: bool

    def public(self):
        return {'from':list(self.pair),'limit':self.limit,'evaluation':self.evaluation,
                'sources':self.active_terms,'complete_provenance':self.source_complete}

    def visible(self):
        return {**self.evaluation,'limit':self.limit,'complete_provenance':self.source_complete}


@dataclass(frozen=True, slots=True)
class Preview:
    selected: object
    available: tuple

    def row(self):
        return {'preview':self.selected.rail_label,'supported':list(self.selected.issued),
                'alternatives':[choice.row() for choice in self.available]}
