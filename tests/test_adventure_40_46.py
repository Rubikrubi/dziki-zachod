"""Witnesses for optional branches through real gameplay inputs, from level start."""

import random
import pygame
import pytest
from app import App
from game_loop import STEP_SECONDS as STEP
from game_session import GameSession
from levels import LEVELS, TILE
from night_run import axis_to

class Play:
    def __init__(self, app, n):
        self.n=n; app.test_level=n-1; random.seed(620+n)
        self.game=GameSession(app,n-1)
        self.level=LEVELS[n-1]
        self.frame=0
        self.last_jump=-1000
    @property
    def p(self):return self.game.player
    @property
    def xy(self):return self.p.rect.midbottom
    def step(self, target=None, *, jump=False, up=False, down=False, dynamite=False, shoot=True):
        self.frame+=1
        g=self.game
        g.reset_frame_inputs()
        x,y=self.xy
        g.pad_axis_x=axis_to(target-x) if target is not None else 0
        g.pad_hat_y=1 if up else -1 if down else 0
        g.pad_jump_held=True
        if jump:
            g.jump_pressed=g.space_pressed=True
            self.last_jump=self.frame
        g.dynamite_pressed=dynamite
        if shoot:
            lined=g.first_enemy_in_line(x,self.p.rect.centery-2,self.p.facing)
            if lined is not None and abs(lined.rect.centerx-x)<430:g.shoot_pressed=True
        now=g.scene_started_at+round(self.frame*STEP*1000)
        g.update(STEP,now)
        assert not g.dead,(self.n,'dead',self.xy)
    def until(self, condition, target=None, limit=500, **keys):
        for _ in range(limit):
            if condition():return
            self.step(target() if callable(target) else target, **keys)
        raise AssertionError((self.n,'timedout',self.xy,self.p.grounded,self.p.on_ladder,self.p.vel))
    def route(self,until_x,upper=False):
        crossed=set()
        jumps=self.level["night"]["crossings" if upper else "lower_crossings"]
        for _ in range(6500):
            x,y=self.xy
            if x>=until_x:return
            first=next((k for k,c in enumerate(jumps) if x<c[1]*TILE+12),None)
            jump=False
            if first is not None:
                a,b,s,t,kind=jumps[first]
                a,b=a*TILE,b*TILE
                lead=(10 if b-a>=5*TILE else (43 if t<s else 27)) if upper else (31 if t<s else 23)
                if self.p.grounded and self.frame-self.last_jump>12 and ((first not in crossed and a-lead<=x<=a+23) or
                        (a-25<x<b+10 and (abs(y-s*TILE)>4 or first in crossed))):
                    jump=True;crossed.add(first)
            if not jump and self.p.grounded and self.frame-self.last_jump>100 and (first is None or x<jumps[first][0]*TILE-600):
                jump=any(e.active and 0<e.rect.centerx-x<100 and abs(e.rect.centery-self.p.rect.centery)<70 for e in self.game.world.enemies)
            self.step(until_x+150,jump=jump)
        raise AssertionError((self.n,"route",self.xy,until_x))
    def stand(self,target,*,limit=500):
        self.until(lambda:abs(self.xy[0]-target)<14 and self.p.grounded,target,limit=limit)
    def jump(self,target,y=None):
        assert self.p.grounded,(self.n,"not grounded",self.xy)
        self.step(target,jump=True)
        for _ in range(20):self.step(target)
        self.until(lambda:self.p.grounded and abs(self.xy[0]-target)<19 and (y is None or abs(self.xy[1]-y)<4),target)
    def climb(self,x,y):
        self.until(lambda:self.xy[1]<y,x,up=True,limit=1400)
    def off_ladder(self,target,y=None):
        self.step(target,jump=True)
        for _ in range(20):self.step(target)
        self.until(lambda:self.p.grounded and abs(self.xy[0]-target)<20 and (y is None or abs(self.xy[1]-y)<4),target)
    def chest(self,c,r):
        return next(t for t in self.game.world.chests if t.x==X(c) and t.bottom==(r+1)*TILE-2)
    def pickup(self,c,r):
        return next(t for t in self.game.world.pickups if t.x==X(c) and t.y==X(r))

def X(c):return c*TILE+TILE//2
def ledge(r):return r*TILE-TILE//4

def sky(p):
    p.route(X(27))
    p.stand(X(28))
    p.jump(X(29),ledge(25))
    p.stand(X(30))
    p.jump(X(33),ledge(22))
    p.stand(X(35))
    p.jump(X(38),ledge(19))
    p.stand(X(39))
    assert p.chest(38,18).opened
    assert all(not p.pickup(*cell).active for cell in ((29,24),(34,21),(39,18)))

def gunpowder(p,buy=True):
    p.route(X(22));p.stand(X(24))
    if buy:
        p.until(lambda:p.game.active_shop is not None,X(24))
        g=p.game
        idx=next(i for i,offer in enumerate(g.shop_items(g.active_shop)) if offer["key"]=="dynamite")
        g.handle_event(pygame.event.Event(pygame.KEYDOWN,key=(pygame.K_1,pygame.K_2,pygame.K_3,pygame.K_4,pygame.K_5)[idx]))
        assert g.dynamites>=2
    p.stand(X(26))
    p.climb(X(26),ledge(24)-28)
    p.off_ladder(X(28),ledge(24))
    assert p.game.dynamites>=1
    p.stand(X(29))
    p.step(X(27),dynamite=True)
    p.stand(X(27))
    for _ in range(205):p.step(X(27))
    assert not {t.rect.topleft for t in p.game.world.tiles if t.kind=="destructible"}.intersection({(31*TILE,r*TILE) for r in range(21,24)})
    p.stand(X(36))
    assert p.chest(36,23).opened and not p.pickup(34,23).active
    p.jump(X(37),24*TILE)
    assert not p.pickup(37,22).active
    p.until(lambda:p.p.grounded and p.xy[1]==28*TILE,X(26))

def factory(p):
    p.route(X(23));p.stand(X(25))
    p.jump(X(25))
    assert p.xy[1]<ledge(26),p.xy
    moving=next(mp for mp in p.game.world.moving if mp.base.x==X(28) and mp.base.y==X(23))
    p.step(moving.rect.centerx,jump=True)
    for _ in range(20):p.step(moving.rect.centerx)
    p.until(lambda:p.p.grounded and p.xy[1]<=24*TILE,lambda:moving.rect.centerx)
    p.jump(X(34),ledge(21))
    p.stand(X(37))
    assert p.chest(36,20).opened
    assert not p.pickup(34,20).active and not p.pickup(37,20).active

def willow(p):
    p.route(X(95));p.stand(X(98))
    p.jump(X(98),ledge(25))
    p.jump(X(102),ledge(24))
    p.stand(X(103))
    box=next(b for b in p.game.world.coin_boxes if b.rect.center==(X(103),X(21)))
    p.step(X(103),jump=True)
    p.until(lambda:box.coins<3,X(103))
    p.stand(X(105))
    assert all(not p.pickup(*cell).active for cell in ((98,24),(105,23)))

def ice(p):
    p.route(X(57));p.stand(X(61))
    p.jump(X(62),ledge(25))
    p.jump(X(62),ledge(22))
    p.climb(X(64),ledge(20)+34)
    p.off_ladder(X(66),ledge(20))
    p.stand(X(67))
    assert all(not p.pickup(*cell).active for cell in ((62,21),(66,19),(67,19)))

def rampart(p):
    p.route(X(137));p.stand(X(139))
    p.until(lambda:p.game.active_shop is not None,X(139))
    p.route(X(147));p.stand(X(152))
    p.climb(X(152),13*TILE-208)
    p.stand(X(157))
    p.route(X(174),upper=True)
    p.stand(X(175))
    p.climb(X(175),6*TILE-28)
    p.off_ladder(X(178),6*TILE)
    p.stand(X(184))
    assert p.chest(183,5).opened
    assert all(not p.pickup(*cell).active for cell in ((179,5),(184,5)))
    assert not any(e.active and e.rect.top < 6*TILE and X(174) < e.rect.centerx < X(188)
                   and e.type=="outlaw" for e in p.game.world.enemies)
    p.until(lambda:p.xy[1]>=12*TILE-2,X(175),limit=900,down=True)
    p.stand(X(180))

def mail(p):
    p.route(X(81));p.stand(X(84))
    p.climb(X(84),ledge(22)-30)
    p.off_ladder(X(81),ledge(22))
    p.jump(X(77))
    assert p.xy[1]<ledge(22),p.xy
    p.jump(X(74),ledge(20))
    p.stand(X(73))
    assert p.chest(73,19).opened
    assert all(not p.pickup(*cell).active for cell in ((81,21),(74,19)))


ROUTES = {40: sky, 41: gunpowder, 42: factory, 43: willow,
          44: ice, 45: rampart, 46: mail}


@pytest.fixture(scope="module")
def adventure_app():
    app = App()
    app.save.update(difficulty="normal", tutorials=False)
    yield app
    pygame.quit()


@pytest.mark.parametrize("number", ROUTES)
def test_adventure_branch_rewards_from_normal_start(adventure_app, number):
    rng = random.getstate()
    try:
        witness = Play(adventure_app, number)
        ROUTES[number](witness)
        assert not witness.game.dead
    finally:
        random.setstate(rng)
