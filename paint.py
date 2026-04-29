import pygame
import math
import sys
from datetime import datetime
from pathlib import Path
from tools import BRUSH_SIZES, flood_fill

pygame.init()

#window with canvas
WINDOW_W, WINDOW_H = 1000, 700
TOOLBAR_H = 140
CANVAS_W  = WINDOW_W
CANVAS_H  = WINDOW_H - TOOLBAR_H

screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
pygame.display.set_caption("TSIS 02 - Paint Extended")
canvas = pygame.Surface((CANVAS_W, CANVAS_H))
canvas.fill((255, 255, 255))
clock  = pygame.time.Clock()

font      = pygame.font.SysFont("arial", 14, bold=True)
hint_font = pygame.font.SysFont("arial", 13)
text_font = pygame.font.SysFont("arial", 22)

#tools and palette 
TOOL_NAMES = [
    "pencil", "line", "rectangle", "circle",
    "square", "right_tri", "eq_tri", "rhombus",
    "eraser", "fill", "text",
]
TOOL_LABELS = {
    "pencil": "PENCIL", "line": "LINE", "rectangle": "RECT",
    "circle": "CIRCLE", "square": "SQUARE", "right_tri": "R-TRI",
    "eq_tri": "EQ-TRI", "rhombus": "RHOMBUS", "eraser": "ERASER",
    "fill": "FILL", "text": "TEXT",
}
PALETTE = [
    (0, 0, 0), (210, 0, 0), (0, 110, 230), (0, 170, 60),
    (255, 165, 0), (155, 30, 220), (0, 200, 200),
    (180, 50, 50), (130, 130, 130), (255, 255, 255),
]
SIZE_LABELS = ["S (1)", "M (2)", "L (3)"]

#state 
current_tool    = "pencil"
current_color   = (0, 0, 0)
brush_size_idx  = 1

is_drawing      = False
start_pos       = None
current_pos     = None
active_stroke   = []   #points collected during pencil/eraser 

#shapes stored as dicts so we can rebuild canvas and delete by right-click
shapes          = []
erase_strokes   = []
fills           = []   
texts           = []   

#text tool
text_active     = False
text_pos        = None
text_buffer     = ""

save_message    = None   

#build toolbar rects
tool_buttons  = []
color_buttons = []
size_buttons  = []

def build_toolbar():
    btn_w, btn_h = 112, 28
    for i, name in enumerate(TOOL_NAMES):
        x = 8  + (i % 4) * (btn_w + 5)
        y = 8  + (i // 4) * (btn_h + 5)
        tool_buttons.append((name, pygame.Rect(x, y, btn_w, btn_h)))

    swatch = 26
    for i, col in enumerate(PALETTE):
        x = 500 + (i % 5) * (swatch + 4)
        y = 8   + (i // 5) * (swatch + 4)
        color_buttons.append((col, pygame.Rect(x, y, swatch, swatch)))

    for i in range(3):
        size_buttons.append((i, pygame.Rect(672, 8 + i * 33, 62, 28)))

build_toolbar()

def brush_size():
    return BRUSH_SIZES[brush_size_idx]

def get_canvas_pos(screen_pos):
    """Convert screen coordinates to canvas coordinates."""
    sx, sy = screen_pos
    cy = sy - TOOLBAR_H
    if 0 <= sx < CANVAS_W and 0 <= cy < CANVAS_H:
        return (sx, cy)
    return None

def drag_rect(a, b):
    return pygame.Rect(min(a[0],b[0]), min(a[1],b[1]),
                       abs(a[0]-b[0]), abs(a[1]-b[1]))

def square_rect(a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    side = min(abs(dx), abs(dy))
    if side == 0:
        return None
    x = a[0] if dx >= 0 else a[0] - side
    y = a[1] if dy >= 0 else a[1] - side
    return pygame.Rect(x, y, side, side)

def right_tri_points(a, b):
    r = drag_rect(a, b)
    if r.width == 0 or r.height == 0:
        return []
    return [(r.left, r.bottom), (r.left, r.top), (r.right, r.bottom)]

def eq_tri_points(a, b):
    r = drag_rect(a, b)
    if r.width == 0 or r.height == 0:
        return []
    side = r.width
    tri_h = int(math.sqrt(3) / 2 * side)
    #make less the height if triangle is taller than bounding box
    if tri_h > r.height:
        side = max(2, int(r.height / (math.sqrt(3) / 2)))
        tri_h = int(math.sqrt(3) / 2 * side)
    top_y = r.top + (r.height - tri_h) // 2
    return [(r.centerx, top_y), (r.centerx - side//2, top_y + tri_h),
            (r.centerx + side//2, top_y + tri_h)]

def rhombus_points(a, b):
    r = drag_rect(a, b)
    if r.width == 0 or r.height == 0:
        return []
    return [(r.centerx, r.top), (r.right, r.centery),
            (r.centerx, r.bottom), (r.left, r.centery)]

def seg_dist(point, a, b):
    """Distance from point to line segment a->b (used for right-click hit test)."""
    px, py = point; ax, ay = a; bx, by = b
    dx, dy = bx-ax, by-ay
    if dx == 0 and dy == 0:
        return math.hypot(px-ax, py-ay)
    t = max(0.0, min(1.0, ((px-ax)*dx + (py-ay)*dy) / (dx*dx + dy*dy)))
    return math.hypot(px-ax-t*dx, py-ay-t*dy)

#draw one shape dict onto a surface 
def draw_shape(surface, shape):
    col   = tuple(shape["color"])
    width = int(shape["width"])
    stype = shape["type"]

    if stype == "stroke":
        pts = list(shape["points"])
        if len(pts) == 1:
            pygame.draw.circle(surface, col, pts[0], max(1, width//2))
        else:
            pygame.draw.lines(surface, col, False, pts, width)
    elif stype == "line":
        pygame.draw.line(surface, col, tuple(shape["p1"]), tuple(shape["p2"]), width)
    elif stype in ("rectangle", "square"):
        pygame.draw.rect(surface, col, pygame.Rect(shape["rect"]), width=width)
    elif stype == "circle":
        pygame.draw.ellipse(surface, col, pygame.Rect(shape["rect"]), width=width)
    elif stype in ("right_tri", "eq_tri", "rhombus"):
        pygame.draw.polygon(surface, col, list(shape["points"]), width=width)

#rebuild canvas from stored shape lists
def rebuild_canvas():
    """Redraw everything from scratch — called after right-click delete."""
    canvas.fill((255, 255, 255))
    for s in shapes:        draw_shape(canvas, s)
    for s in erase_strokes: draw_shape(canvas, s)
    for f in fills:         flood_fill(canvas, f["pos"], f["color"])
    for t in texts:
        canvas.blit(text_font.render(t["text"], True, t["color"]), t["pos"])

#hit test for right-click delete 
def shape_hit(pt, shape):
    stype = shape["type"]
    if stype == "stroke":
        pts = list(shape["points"])
        thresh = max(6, int(shape["width"]) + 3)
        if len(pts) == 1:
            return math.hypot(pt[0]-pts[0][0], pt[1]-pts[0][1]) <= thresh
        return any(seg_dist(pt, pts[i], pts[i+1]) <= thresh for i in range(len(pts)-1))
    if stype == "line":
        return seg_dist(pt, tuple(shape["p1"]), tuple(shape["p2"])) <= max(6, int(shape["width"])+3)
    if stype in ("rectangle", "circle", "square"):
        return pygame.Rect(shape["rect"]).inflate(8, 8).collidepoint(pt)
    if stype in ("right_tri", "eq_tri", "rhombus"):
        pts = list(shape["points"])
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return pygame.Rect(min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys)).inflate(8,8).collidepoint(pt)
    return False

#commit a finished shape to canvas and shapes list
def commit_shape(end):
    sp  = start_pos
    bs  = brush_size()

    if current_tool == "pencil" and active_stroke:
        shapes.append({"type":"stroke","points":list(active_stroke),"color":current_color,"width":bs})

    elif current_tool == "line":
        shapes.append({"type":"line","p1":sp,"p2":end,"color":current_color,"width":bs})

    elif current_tool == "eraser" and active_stroke:
        erase_strokes.append({"type":"stroke","points":list(active_stroke),"color":(255,255,255),"width":22})

    elif current_tool == "rectangle":
        r = drag_rect(sp, end)
        if r.width and r.height:
            shapes.append({"type":"rectangle","rect":r,"color":current_color,"width":bs})

    elif current_tool == "circle":
        r = drag_rect(sp, end)
        if r.width and r.height:
            shapes.append({"type":"circle","rect":r,"color":current_color,"width":bs})

    elif current_tool == "square":
        r = square_rect(sp, end)
        if r: shapes.append({"type":"square","rect":r,"color":current_color,"width":bs})

    elif current_tool == "right_tri":
        pts = right_tri_points(sp, end)
        if pts: shapes.append({"type":"right_tri","points":pts,"color":current_color,"width":bs})

    elif current_tool == "eq_tri":
        pts = eq_tri_points(sp, end)
        if pts: shapes.append({"type":"eq_tri","points":pts,"color":current_color,"width":bs})

    elif current_tool == "rhombus":
        pts = rhombus_points(sp, end)
        if pts: shapes.append({"type":"rhombus","points":pts,"color":current_color,"width":bs})

    rebuild_canvas()

#save canvas as PNG
def save_canvas():
    global save_message
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    d  = Path(__file__).resolve().parent / "screens"
    d.mkdir(exist_ok=True)
    pygame.image.save(canvas, str(d / f"canvas_{ts}.png"))
    save_message = (f"Saved: canvas_{ts}.png", pygame.time.get_ticks() + 3000)

#draw toolbar
def draw_toolbar():
    pygame.draw.rect(screen, (228,230,238), (0,0,WINDOW_W,TOOLBAR_H))
    pygame.draw.line(screen, (155,158,175), (0,TOOLBAR_H),(WINDOW_W,TOOLBAR_H), 2)

    for name, rect in tool_buttons:
        active = name == current_tool
        pygame.draw.rect(screen, (75,140,255) if active else (205,210,222), rect, border_radius=7)
        pygame.draw.rect(screen, (90,90,105), rect, width=1, border_radius=7)
        lbl = font.render(TOOL_LABELS[name], True, (255,255,255) if active else (20,20,30))
        screen.blit(lbl, lbl.get_rect(center=rect.center))

    for col, rect in color_buttons:
        pygame.draw.rect(screen, col, rect, border_radius=4)
        w = 3 if col == current_color else 1
        pygame.draw.rect(screen, (10,10,10) if col==current_color else (90,90,100), rect, width=w, border_radius=4)

    for idx, rect in size_buttons:
        active = idx == brush_size_idx
        pygame.draw.rect(screen, (75,140,255) if active else (205,210,222), rect, border_radius=6)
        lbl = font.render(SIZE_LABELS[idx], True, (255,255,255) if active else (20,20,30))
        screen.blit(lbl, lbl.get_rect(center=rect.center))

    #hint bar
    if text_active:
        hint = f'TEXT MODE  typing: "{text_buffer}"  |  Enter = confirm   Esc = cancel'
    else:
        hint = "Drag = draw  |  Right-click = delete shape  |  1/2/3 = size  |  Ctrl+S = save  |  Esc = quit"
    screen.blit(hint_font.render(hint, True, (50,50,60)), (8, 118))

    if save_message:
        msg, exp = save_message
        if pygame.time.get_ticks() < exp:
            screen.blit(hint_font.render(msg, True, (20,130,20)), (700, 118))

#draw live preview while dragging 
def draw_preview():
    if text_active and text_pos:
        preview = text_font.render(text_buffer + "|", True, current_color)
        screen.blit(preview, (text_pos[0], text_pos[1] + TOOLBAR_H))
        return

    if not is_drawing or not start_pos or not current_pos:
        return

    sp  = start_pos
    cp  = current_pos
    col = current_color
    bs  = brush_size()
    t   = current_tool

    if t == "pencil":
        shifted = [(x, y+TOOLBAR_H) for x,y in active_stroke]
        if len(shifted) == 1: pygame.draw.circle(screen, col, shifted[0], max(1,bs//2))
        elif len(shifted) > 1: pygame.draw.lines(screen, col, False, shifted, bs)

    elif t == "eraser":
        shifted = [(x, y+TOOLBAR_H) for x,y in active_stroke]
        if len(shifted) == 1: pygame.draw.circle(screen, (255,255,255), shifted[0], 11)
        elif len(shifted) > 1: pygame.draw.lines(screen, (255,255,255), False, shifted, 22)

    elif t == "line":
        pygame.draw.line(screen, col, (sp[0],sp[1]+TOOLBAR_H), (cp[0],cp[1]+TOOLBAR_H), max(1,bs))
    elif t == "rectangle":
        pygame.draw.rect(screen, col, drag_rect(sp,cp).move(0,TOOLBAR_H), width=max(1,bs))
    elif t == "circle":
        r = drag_rect(sp,cp).move(0,TOOLBAR_H)
        if r.width and r.height: pygame.draw.ellipse(screen, col, r, width=max(1,bs))
    elif t == "square":
        r = square_rect(sp,cp)
        if r: pygame.draw.rect(screen, col, r.move(0,TOOLBAR_H), width=max(1,bs))
    elif t == "right_tri":
        pts = right_tri_points(sp,cp)
        if pts: pygame.draw.polygon(screen, col, [(x,y+TOOLBAR_H) for x,y in pts], width=max(1,bs))
    elif t == "eq_tri":
        pts = eq_tri_points(sp,cp)
        if pts: pygame.draw.polygon(screen, col, [(x,y+TOOLBAR_H) for x,y in pts], width=max(1,bs))
    elif t == "rhombus":
        pts = rhombus_points(sp,cp)
        if pts: pygame.draw.polygon(screen, col, [(x,y+TOOLBAR_H) for x,y in pts], width=max(1,bs))

#event handlers
def handle_keydown(event):
    global current_tool, brush_size_idx, text_active, text_buffer, text_pos, save_message

    if text_active:
        if event.key == pygame.K_RETURN:
            if text_buffer:
                texts.append({"pos":text_pos,"text":text_buffer,"color":current_color})
                canvas.blit(text_font.render(text_buffer, True, current_color), text_pos)
            text_active = False; text_buffer = ""; text_pos = None
        elif event.key == pygame.K_ESCAPE:
            text_active = False; text_buffer = ""; text_pos = None
        elif event.key == pygame.K_BACKSPACE:
            text_buffer = text_buffer[:-1]
        elif event.unicode and event.unicode.isprintable():
            text_buffer += event.unicode
        return

    mods = pygame.key.get_mods()
    if event.key == pygame.K_ESCAPE:
        pygame.event.post(pygame.event.Event(pygame.QUIT))
    elif event.key == pygame.K_s and (mods & pygame.KMOD_CTRL):
        save_canvas()
    elif event.key == pygame.K_1: brush_size_idx = 0
    elif event.key == pygame.K_2: brush_size_idx = 1
    elif event.key == pygame.K_3: brush_size_idx = 2

def handle_left_down(pos):
    global current_tool, current_color, brush_size_idx
    global is_drawing, start_pos, current_pos, active_stroke
    global text_active, text_pos, text_buffer

    mx, my = pos

    #toolbar clicks
    for name, rect in tool_buttons:
        if rect.collidepoint(mx, my):
            current_tool = name; text_active = False; return
    for col, rect in color_buttons:
        if rect.collidepoint(mx, my):
            current_color = col; return
    for idx, rect in size_buttons:
        if rect.collidepoint(mx, my):
            brush_size_idx = idx; return

    #canvas clicks
    cp = get_canvas_pos(pos)
    if cp is None:
        return

    if current_tool == "fill":
        fills.append({"pos": cp, "color": current_color})
        flood_fill(canvas, cp, current_color)
    elif current_tool == "text":
        text_active = True; text_pos = cp; text_buffer = ""
    elif current_tool in ("pencil", "eraser"):
        is_drawing = True; start_pos = cp; current_pos = cp
        active_stroke = [cp]
        col = current_color if current_tool == "pencil" else (255, 255, 255)
        pygame.draw.circle(canvas, col, cp, max(1, brush_size()//2))
    else:
        is_drawing = True; start_pos = cp; current_pos = cp

def handle_motion(pos):
    global current_pos, active_stroke
    if not is_drawing:
        return
    cp = get_canvas_pos(pos)
    if cp is None:
        return
    current_pos = cp
    if current_tool == "pencil":
        if active_stroke: pygame.draw.line(canvas, current_color, active_stroke[-1], cp, brush_size())
        active_stroke.append(cp)
    elif current_tool == "eraser":
        if active_stroke: pygame.draw.line(canvas, (255,255,255), active_stroke[-1], cp, 22)
        active_stroke.append(cp)

def handle_right_down(pos):
    cp = get_canvas_pos(pos)
    if cp is None:
        return
    #delete the topmost shape that was right-clicked
    for i in range(len(shapes)-1, -1, -1):
        if shape_hit(cp, shapes[i]):
            del shapes[i]; rebuild_canvas(); return

def handle_left_up(pos):
    global is_drawing, start_pos, current_pos, active_stroke
    if not is_drawing:
        return
    end = get_canvas_pos(pos) or current_pos
    if start_pos and end:
        commit_shape(end)
    is_drawing = False; start_pos = None; current_pos = None; active_stroke = []

#main loop 
while True:
    clock.tick(60)
    screen.fill((220, 222, 228))
    screen.blit(canvas, (0, TOOLBAR_H))
    draw_toolbar()
    draw_preview()
    pygame.display.flip()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit(); sys.exit()
        elif event.type == pygame.KEYDOWN:
            handle_keydown(event)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            handle_left_down(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            handle_right_down(event.pos)
        elif event.type == pygame.MOUSEMOTION:
            handle_motion(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            handle_left_up(event.pos)