#include "quad.h"
#include <stdio.h>
#include <string.h>
#define V(x,y,u,v) {{x,y},{1,1,1,1},{u,v}}
int main(void){
    AirVertex vertices[]={V(-1,1,0,0),V(1,1,1,0),V(-1,-1,0,1),V(1,-1,1,1)};
    uint16_t idx[]={0,1,2,2,1,3};
    AirParams p={.projection={1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1},.alpha={1,1,1,1}};
    uint8_t atlas[]={255,0,0,255, 0,255,0,255, 0,0,255,255, 255,255,0,255};
    uint8_t out[16*16*4];
    for(unsigned mode=0;mode<3;mode++){
        p.mode=mode; p.opaque=mode==1;
        if(mode==2)p.alpha[0]=0;
        int result=sfhe_vk_render(vertices,4,idx,6,&p,atlas,2,2,out,16,16);
        if(result){fprintf(stderr,"Vulkan error %d\n",result);return 1;}
        for(int i=0;i<256;i++){
            int texel=(i/128)*2+(i%16>=8);
            for(int ch=0;ch<4;ch++){
                int expected=mode==0?255:mode==2 && !ch?0:atlas[texel*4+ch];
                if(out[4*i+ch]!=expected){fprintf(stderr,"Mismatch %u %d %d\n",mode,i,ch);return 2;}
            }
        }
    }
    idx[2]=4;
    if(!sfhe_vk_render(vertices,4,idx,6,&p,atlas,2,2,out,16,16))return 3;
    puts("Vulkan quad modes, UV orientation and bounds passed");
}
