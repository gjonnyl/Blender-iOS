// SPDX-License-Identifier: GPL-3.0-or-later
// SDK compile check only. No result here is linked into the app.
#include "GHOST_IOSGestureDelta.hh"
#include "GHOST_IOSDrawable.hh"
#include "GHOST_IOSTouchMode.hh"
#include "GHOST_IOSPencilContact.hh"
#include "wm_ios_empty_startup.hh"
static_assert(blender::ios::use_empty_startup(true, true, nullptr, nullptr, true, false));
static_assert(!blender::ios::use_empty_startup(false, true, nullptr, nullptr, true, false));
extern "C" int ioswb_r03_sanity()
{
  GHOST_IOSGestureMotion pan;
  GHOST_IOSGestureDelta pinch;
  int x=0, y=0, zoom=0;
  for(int i=0;i<32;++i) {
    x+=pan.x.step(.25);
    y+=pan.y.step(-.125);
    zoom+=pinch.step(.0625);
  }
  const auto extent=GHOST_IOSDrawable::extent(2556,1179);
  GHOST_IOSPencilContact pencil;
  pencil.touchBegan(1.0,2.0);
  return x==8 && y==-4 && zoom==2 && !pencil.acceptsFingerTap() &&
         extent.matches(2556,1179) && !extent.matches(1179,2556) ? 0 : 1;
}
#ifdef IOSWB_HOST_TEST
int main() {return ioswb_r03_sanity();}
#endif
