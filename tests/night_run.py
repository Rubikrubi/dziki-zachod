"""Odtwarza sterowanie na nocnych planszach w prawdziwej sesji gry.

Bez zmian zdrowia, pozycji, grawitacji, amunicji czy AI. W razie
załadowania innego świata zapis wejść może nie dojść do mety.
"""
import math
import random

import pygame
from game_loop import STEP_SECONDS as STEP
from game_session import GameSession
from levels import LEVELS, TILE

def axis_to(error):
    return math.copysign(min(1.0, .24 + abs(error)/90),error) if abs(error)>6 else 0.0

def run_route(app,index,offset=0,style=0,*,draw=False,snapshot=None,fast_run=False,observe=None,resume=None):
    """Drive the established route or continue the upper lane in a live session."""
    if resume is None:
        random.seed(621+index)
        app.test_level=index
        game=GameSession(app,index)
        first_frame = 1
        mode = "lower"
    else:
        game, last_frame = resume
        assert game.level_index == index and not game.dead and not game.level_done
        assert game.player.rect.centerx >= 154 * TILE
        first_frame = last_frame + 1
        mode = "upper"
    init=game.scene_started_at
    meta=LEVELS[index]["night"]
    upper=meta["crossings"]
    lower=meta["lower_crossings"]
    sx, sy, kind=meta["upland_treasures"][0]
    secret=next(it for it in game.world.pickups if int(it.x)//TILE==sx and int(it.y)//TILE==sy)
    climb_col,climb_dst=meta["upper_ladder"],13
    ladder_x=(climb_col+.5)*TILE
    climb_y=climb_dst*TILE-208
    crossed=set()
    prev_jump=-1000
    trace=[]
    spring_pending=set()
    saved_picture=False
    snapshot_x = game.world.world_w - 100 * TILE
    budget = 13000
    for frame in range(first_frame, first_frame+budget):
        p=game.player
        x,y=p.rect.midbottom
        game.reset_frame_inputs()
        game.pad_hat_y=0
        game.pad_jump_held=True
        jump=False
        target=None
        if mode=="lower" and x>ladder_x-220:
            mode="climb"
            trace.append((mode,x,y))
        if mode=="climb":
            if y>climb_y:
                game.pad_axis_x=axis_to(ladder_x-x)
                if abs(x-ladder_x)<25:
                    game.pad_hat_y=1
            else:
                mode="upper" if fast_run else "bonus"
                trace.append((mode,x,y))
        if mode=="bonus":
            if not secret.active:
                mode="upper"
                trace.append((mode,x,y))
            else:
                error=secret.x-x
                game.pad_axis_x=axis_to(error)
                if abs(error)<17 and abs(p.vel.x)<80 and p.grounded and frame-prev_jump>150:
                    jump=True

        if mode in ("upper","lower"):
            high=mode=="upper"
            direction=1
            game.pad_axis_x=float(direction)
            cuts=upper if high else lower
            # The next landing edge is measured along the route.
            travel_x=direction*x
            def lips(c):
                edge, far, *_=c
                return direction*edge*TILE,direction*far*TILE
            target=next((k for k,c in enumerate(cuts) if travel_x<lips(c)[1]+12),None)
            if target is not None:
                source, land, src,dst,kind=cuts[target]
                edge,far=lips(cuts[target])
                gap=abs(source-land)
                default=(10 if gap>=5 else (43 if dst<src else 27)) if high else (31 if dst<src else 23)
                takeoff=edge-default+(offset if high else 0)
                key=mode,target
                from_ground=abs(y-src*TILE)<=4
                if (kind=="S" and key not in spring_pending and not p.grounded and p.vel.y < -790
                    and edge-178 < travel_x < edge):
                    spring_pending.add(key)
                    crossed.add(key)
                    trace.append((key,"spr",x,y))
                if p.grounded and frame-prev_jump>12:
                    if ((key not in crossed and takeoff<=travel_x<=edge+23) or
                        (edge-25<travel_x<far+10 and (not from_ground or key in crossed))):
                        jump=True
                        crossed.add(key)
                        trace.append((key,"jmp",x,y))
            if not jump and style%3!=2 and (target is None or travel_x<lips(cuts[target])[0]-(400 if style%3==1 else 600)):
                if frame-prev_jump>100 and p.grounded:
                    for enemy in game.world.enemies:
                        if not enemy.active or enemy.falling_in_hole: continue
                        dx=(enemy.rect.centerx-x)*direction
                        dy=enemy.rect.centery-p.rect.centery
                        if 0 < dx < (100 if style%3==0 else 145) and abs(dy) < 70:
                            jump=True
                            break

        lined=game.first_enemy_in_line(x,p.rect.centery-2,p.facing)
        if lined is not None and abs(lined.rect.centerx-x)<(430 if style%3==0 else 590):
            game.shoot_pressed=True
        if jump:
            game.jump_pressed=game.space_pressed=True
            prev_jump=frame
        now=init+round(frame*STEP*1000)
        game.update(STEP,now)
        if observe is not None and observe(game, frame, now):
            return game,frame,trace,not secret.active,saved_picture
        if draw and (frame%120==0 or frame==1):
            game.draw(app.screen,now)
        if snapshot and not saved_picture and mode=="upper" and x>snapshot_x and p.grounded:
            game.draw(app.screen,now)
            pygame.image.save(pygame.transform.smoothscale(app.screen,(880,495)),snapshot)
            saved_picture=True
        if game.level_done or game.dead:
            return game,frame,trace,not secret.active,saved_picture
    return game,frame,trace,not secret.active,saved_picture
