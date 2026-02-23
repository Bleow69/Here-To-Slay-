#card system and definitions

class BaseCard:
        def __init__(self, card_id, name, card_type, description, requires_target=False, is_instant=False):
            self.card_id = card_id
            self.name = name
            self.card_type = card_type
            self.description = description
            self.requires_target = requires_target
            self.is_instant = is_instant
        
        def validate_play():
            
        def resolve():
            
        
         


class HeroCard(BaseCard):


class ItemCard(BaseCard):


class MagicCard(BaseCard):


class ModifierCard(BaseCard):

    
class ChallengeCard(BaseCard):


class MonsterCard(BaseCard):
    

class Deck():
    def __init__(self, cards, discard_pile=None):
        self.cards = cards
        self.discard_pile = discard_pile if discard_pile is not None else []
    
    #shuffle the deck
    def shuffle(self):
        import random
        random.shuffle(self.cards)
    
    #draw a card from the top of the deck, reshuffling discard pile if deck is empty
    def draw(self, num=1):
        drawn_cards = []
        for _ in range(num):
            if not self.cards:
                self.reshuffle_discard_into_deck()
                if not self.cards:
                    break  # No cards left to draw
            drawn_cards.append(self.cards.pop(0))
        return drawn_cards
    
    #discard a card to the discard pile
    def discard(self, card):
        self.discard_pile.append(card)
        
    #reshuffle the discard pile back into the deck when the deck runs out of cards
    def reshuffle_discard_into_deck(self):
        self.cards.extend(self.discard_pile)
        self.discard_pile.clear()
        self.shuffle()
    
    #reset the deck to its initial state (for testing or new game)
    def reset(self):
        self.cards.clear()
        self.discard_pile.clear()
