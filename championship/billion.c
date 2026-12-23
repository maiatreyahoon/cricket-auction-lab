// Independent streaming Monte Carlo with four valuation models and paired portfolios.
#include <stdint.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
#define B 6
static uint64_t state;
static inline double u(void) {
    uint64_t x=(state+=UINT64_C(0x9e3779b97f4a7c15));
    x=(x^(x>>30))*UINT64_C(0xbf58476d1ce4e5b9);
    x=(x^(x>>27))*UINT64_C(0x94d049bb133111eb);
    return ((x^(x>>31))>>12)*0x1p-52+0x1p-53;
}
static double next(void){double d; if(scanf("%lf",&d)!=1)exit(2);return d;}
static double cdf[2][30001],pay[4][17],h[42][4],valid[4][42],fair[4][4],prob[4];
static int num[4],w[B][4];
typedef struct {int64_t n,loss,profit,win,tail,fixed;double sum;} Stats;
static Stats runs[4][4][B];
int main(int argc,char **argv){
    assert(argc==3);
    state=strtoull(argv[1],0,10);
    int64_t N=atoll(argv[2]); int hurdle=(int)next();
    for(int i=0;i<4;i++)prob[i]=next();
    for(int j=0;j<42;j++)for(int i=0;i<4;i++){
        h[j][i]=next();if(h[j][i]>=0)valid[i][num[i]++]=h[j][i];
    }
    for(int j=0;j<4;j++)for(int i=0;i<4;i++)fair[j][i]=next()/(1+4*prob[i]);
    for(int i=0;i<4;i++)for(int j=0;j<=16;j++)pay[i][j]=next();
    for(int j=0;j<B;j++)for(int i=0;i<4;i++){w[j][i]=(int)next();assert(w[j][i]>=0&&w[j][i]<=16);}
    for(int i=0;i<2;i++)for(int j=0;j<=30000;j++)cdf[i][j]=next();
    for(int64_t t=0;t<N;t++){
        int scenario=t%4, model=(t/4)%4;
        double score[4]={0},sd=scenario==3?.30:.15;
        for(int day=0;day<5;day++){
            int j=(int)(u()*42);
            for(int i=0;i<4;i++){
                if(day && u()>prob[i])continue;
                double v=h[j][i];
                score[i]+=v>=0?v:valid[i][(int)(u()*num[i])];
            }
        }
        for(int i=0;i<4;i+=2){
            double len=sqrt(-2*log(u()))*sd,ang=6.283185307179586*u();
            score[i]*=fair[model][i]*exp(len*cos(ang)-sd*sd/2);
            score[i+1]*=fair[model][i+1]*exp(len*sin(ang)-sd*sd/2);
        }
        double field=u();
        // Conditional partial fills are shared across policies. When adverse, bad fills occur more often.
        int avail[4];
        for(int i=0;i<4;i++){
            double p=scenario==1?.5:(score[i]<pay[i][1]?.9:.45);
            avail[i]=(scenario==1||scenario==2)?0:16;
            if(!avail[i])for(int k=0;k<16;k++)avail[i]+=u()<p;
        }
        for(int j=0;j<B;j++){
            double pnl=scenario==2?-20:0;
            for(int i=0;i<4;i++){
                int qty=(scenario==1||scenario==2)?(int)round(w[j][i]*avail[i]/16.0):w[j][i];
                pnl+=qty*score[i]-pay[i][qty]-qty*(scenario==2?2:1);
            }
            Stats *a=&runs[scenario][model][j];
            a->n++;a->loss+=pnl<0;a->profit+=pnl>0;a->sum+=pnl;a->tail+=pnl< -3000;
            if(pnl>hurdle){a->fixed++;a->win+=field<cdf[scenario==3][pnl>=30000?30000:(int)pnl];}
        }
    }
    for(int i=0;i<4;i++)for(int j=0;j<4;j++)for(int k=0;k<B;k++){
        Stats a=runs[i][j][k];
        printf("%d %d %d %lld %lld %lld %lld %lld %lld %.10f\n",i,j,k,(long long)a.n,(long long)a.loss,(long long)a.profit,(long long)a.win,(long long)a.tail,(long long)a.fixed,a.sum);
    }
}
