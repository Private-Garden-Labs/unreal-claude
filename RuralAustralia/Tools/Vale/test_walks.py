"""Check both river approaches without launching Unreal or rewriting a survey."""
from math import dist
import unittest

import basin
from roof import bridge_passage
from walks import high_water,itinerary


class RiverApproaches(unittest.TestCase):
    def through(self,route,place):
        return any(dist((x,y),basin.NODES[place])<.01 for _,x,y in route)

    def test_detour_retains_spring_targets(self):
        approach=list(itinerary((1,5)))
        remaining=[(stop,stop+1,stop+2) for stop in (2,3,4,6,7,8,1)]
        detour=high_water(approach+remaining)
        self.assertTrue(self.through(approach,"Ford"))
        self.assertFalse(self.through(detour,"Ford"))
        self.assertTrue(self.through(detour,"Crown"))
        self.assertEqual(detour[-8:],[approach[-1],*remaining])
        self.assertEqual([n for n,_,_ in detour if n],[5,2,3,4,6,7,8,1])
        path=detour[:-len(remaining)]
        self.assertLessEqual(max(dist(a[1:],b[1:]) for a,b in zip(path,path[1:])),1.401)
        self.assertEqual(approach,list(itinerary((1,5))))

    def test_return_journey(self):
        route=list(itinerary((5,1),ford_closed=True))
        self.assertTrue(self.through(route,"Crown"))
        self.assertFalse(self.through(route,"Ford"))

    def test_crossing_needs_both_sides_above_the_deck(self):
        x,y=basin.NODES["Crown"]
        z=basin.DECK["Crown"]
        over=[dict(eye=[x,y+offset,z+2]) for offset in (5,1,-3)]
        self.assertEqual(bridge_passage(over)["samples"],3)
        for route in ([],over[:-1],over[::-1],[dict(eye=[x,y+k,z-1]) for k in (5,-3)]):
            with self.assertRaises(ValueError):
                bridge_passage(route)


if __name__=="__main__":
    unittest.main()
