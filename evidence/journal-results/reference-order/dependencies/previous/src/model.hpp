#pragma once
#include "native.hpp"
#include <boost/math/distributions/students_t.hpp>
#include <cmath>
using Real=long double;
constexpr int K=7;
using X=std::array<Real,K>;
using Matrix=std::array<X,K>;
struct Observation { I actor,stratum,cell; X x{};Real y{}; };
using Sample=vector<Observation>;
struct Support {
    I n{},identities{},strata{},singleton{},constant_y{},constant_cell{},varying_id_y{},varying_id_cell{};
    I df() const { return n-strata-K; }
    Real factor() const {return Real(identities)/(identities-1)*Real(n-1)/df();}
};
inline Real critical(I g){
    check(g>1,"at least two identities required");
    return boost::math::quantile(boost::math::students_t_distribution<Real>(g-1),0.975L);
}
inline Real dot(const X& a,const X& b){return std::inner_product(a.begin(),a.end(),b.begin(),0.0L);}
inline X product(const Matrix& a,const X& b){
    X out{};
    for(int k=0;k<K;++k)out[k]=dot(a[k],b);
    return out;
}
inline void add(X& a,const X& b,Real f=1.L){for(int k=0;k<K;++k)a[k]+=b[k]*f;}
inline void outer(Matrix& a,const X& b){
    for(int i=0;i<K;++i)add(a[i],b,b[i]);
}
inline void scale(X& a,Real f){for(Real& x:a)x*=f;}
inline void clear_column(Matrix& a,Matrix& inverse,int i,int j){
    Real f=-a[j][i];
    add(a[j],a[i],f);
    add(inverse[j],inverse[i],f);
}
inline void eliminate(Matrix& a,Matrix& inverse,int i){
    Real pivot=a[i][i];
    check(pivot>0,"singular within-stratum model");
    scale(a[i],1.L/pivot);
    scale(inverse[i],1.L/pivot);
    for(int j=0;j<K;++j)if(i!=j)clear_column(a,inverse,i,j);
}
inline Matrix invert(Matrix a){
    Matrix out{};
    for(int i=0;i<K;++i)out[i][i]=1;
    for(int i=0;i<K;++i)eliminate(a,out,i);
    return out;
}
inline void normalize(Matrix& a,const X& s){
    for(int i=0;i<K;++i)for(int j=0;j<K;++j)a[i][j]/=s[i]*s[j];
}
inline Matrix bread(Matrix a){
    X s{};
    for(int i=0;i<K;++i){check(a[i][i]>0,"missing within variation");s[i]=sqrtl(a[i][i]);}
    normalize(a,s);
    Matrix result=invert(a);
    normalize(result,s);return result;
}
struct Range {
    I start,end;
    template<class Predicate> bool varying(const Sample& r,Predicate f) const {
        for(I i=start+1;i<end;++i)if(f(r[i])!=f(r[start]))return true;
        return false;
    }
    bool varies_y(const Sample& r) const {return varying(r,[](const auto& a){return a.y;});}
    bool varies_cell(const Sample& r) const {return varying(r,[](const auto& a){return a.cell;});}
};
template<class F> void groups(const Sample& r,I Observation::*key,F consume){
    for(I i=0,j=0;i<I(r.size());i=j) {
        while(j<I(r.size()) && r[j].*key==r[i].*key)++j;
        consume(Range{i,j});
    }
}
inline void center(Sample& r,Range g){
    X means{}; Real mean_y=0;
    for(I i=g.start;i<g.end;++i){add(means,r[i].x);mean_y+=r[i].y;}
    const Real weight=1.L/(g.end-g.start);
    for(I i=g.start;i<g.end;++i){add(r[i].x,means,-weight);r[i].y-=mean_y*weight;}
}
inline void summarize_id(const Sample& r,Range g,Support& s){
    ++s.identities;
    s.varying_id_y+=g.varies_y(r);
    s.varying_id_cell+=g.varies_cell(r);
}
inline void transform(Sample& r,Range g,Support& s){
    ++s.strata;
    s.singleton+=g.end-g.start==1;
    s.constant_y+=!g.varies_y(r);
    s.constant_cell+=!g.varies_cell(r);
    center(r,g);
}
inline Support absorb(Sample& r){
    Support s{I(r.size())};
    groups(r,&Observation::actor,[&](Range g){summarize_id(r,g,s);});
    groups(r,&Observation::stratum,[&](Range g){transform(r,g,s);});
    check(s.df()>0 && s.identities>1,"insufficient model observations");
    return s;
}
inline X score(const Sample& r,Range g,const X& beta){
    X result{};
    for(I i=g.start;i<g.end;++i)add(result,r[i].x,r[i].y-dot(r[i].x,beta));
    return result;
}
inline Matrix sandwich(const Sample& r,const Matrix& inv,const X& beta,Real correction){
    Matrix covariance{};
    groups(r,&Observation::actor,[&](Range g){outer(covariance,product(inv,score(r,g,beta)));});
    for(X& row:covariance)scale(row,correction);
    return covariance;
}
struct Regression { Support support;X beta;Matrix covariance; };
inline Regression fit(Sample& r){
    auto support=absorb(r);
    Matrix a{};X b{};
    for(const auto& row:r){outer(a,row.x);add(b,row.x,row.y);}
    auto inv=bread(a);auto beta=product(inv,b);
    return {support,beta,sandwich(r,inv,beta,support.factor())};
}
