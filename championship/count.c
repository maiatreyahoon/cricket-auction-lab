// Sum all five-date outcomes exactly by combining a two-date histogram
// with a cumulative three-date histogram. No Monte Carlo in this file.
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <assert.h>
#define MAX 65536
static int two[MAX], three[MAX];
static int le(int score, int high) {
    return score<0 ? 0 : three[score>high?high:score];
}
int main(void){
    int n,hurdle,rows[42][5],w[4],cost;
    if(scanf("%d%d",&n,&hurdle)!=2 || n<1 || n>42)return 1;
    for(int i=0;i<n;i++)for(int j=0;j<5;j++)if(scanf("%d",&rows[i][j])!=1)return 1;
    puts("slot1,slot2,slot3,slot4,debit,paths,losses,breakeven,above_leader,below_minus3000");
    while(scanf("%d%d%d%d%d",w,w+1,w+2,w+3,&cost)==5){
        int d[42]={0},m=0,a=0;
        for(int i=0;i<n;i++){
            for(int j=0;j<4;j++)d[i]+=w[j]*rows[i][j];
            assert(d[i]>=0 && d[i]<MAX/3);
            if(d[i]>m)m=d[i];
            a+=rows[i][4];
        }
        const int end=3*m;
        for(int i=0;i<=end;i++)three[i]=two[i]=0;
        for(int i=0;i<n;i++) for(int j=0;j<n;j++){
            int s=d[i]+d[j];
            if(rows[i][4])two[s]++;
            for(int k=0;k<n;k++)three[s+d[k]]++;
        }
        for(int k=1;k<=end;k++)three[k]+=three[k-1];
        assert(three[end]==n*n*n);
        int64_t total=0,loss=0,zero=0,win=0,tail=0;
        for(int i=0;i<=2*m;i++)if(two[i]){
            int64_t b=two[i]; int target=cost-i;
            total+=b*three[end];
            loss+=b*le(target-1,end);
            zero+=b*(le(target,end)-le(target-1,end));
            win+=b*(three[end]-le(target+hurdle,end));
            tail+=b*le(target-3001,end);
        }
        assert(total==(int64_t)a*n*n*n*n);
        printf("%d,%d,%d,%d,%d,%lld,%lld,%lld,%lld,%lld\n",w[0],w[1],w[2],w[3],cost,(long long)total,(long long)loss,(long long)zero,(long long)win,(long long)tail);
    }
    return 0;
}
