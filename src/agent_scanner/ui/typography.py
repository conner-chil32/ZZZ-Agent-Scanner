"""Bundled typefaces for rendered cards."""
from functools import lru_cache

from PIL import ImageFont

from agent_scanner.paths import ASSETS

B='BarlowCondensed_700Bold'
M='DMMono_400Regular'
F='Montserrat_700Bold'
C='Cinzel_700Bold'
D='CinzelDecorative_900Black'
S='Saira_600SemiBold'
T='Saira_500Medium'
Z='ZenDots_400Regular'

def font(f,size):
    """A bundled font by name, or whatever a style uses in its place."""
    return f(size) if callable(f) else bundled(f,size)

@lru_cache(100)
def bundled(f,size):
    return ImageFont.truetype(str(ASSETS/'fonts'/(f+'.ttf')),size)
