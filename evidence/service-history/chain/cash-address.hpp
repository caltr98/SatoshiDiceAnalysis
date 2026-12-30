#pragma once
#include <openssl/sha.h>
#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>

namespace bch_address {
namespace detail {
using Legacy = std::array<unsigned char,25>; // version, HASH160, four checksum bytes
inline constexpr std::string_view base58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
inline constexpr std::string_view base32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l";
inline constexpr std::string_view prefix = "bitcoincash:";
inline constexpr unsigned hash_bytes[] = {20,24,28,32,40,48,56,64};
inline constexpr std::uint64_t generators[] = {
    0x98f2bc8e61ULL,0x79b76d99e2ULL,0xf33e5fb3c4ULL,0xae2eabe2a8ULL,0x1e4f43e470ULL
};

inline bool digit(Legacy& bytes,std::size_t n) {
    for (auto i=bytes.rbegin();i!=bytes.rend();++i) {
        n+=58u * *i;
        *i=static_cast<unsigned char>(n);
        n>>=8;
    }
    return n==0;
}

template<class Sequence>
inline auto leading(const Sequence& s,unsigned char zero) {
    return std::find_if(s.begin(),s.end(),[zero](unsigned char c){ return c!=zero; })-s.begin();
}

inline bool valid_check(const Legacy& bytes) {
    unsigned char first[SHA256_DIGEST_LENGTH],second[SHA256_DIGEST_LENGTH];
    if (!SHA256(bytes.data(),21,first) || !SHA256(first,sizeof first,second))
        throw std::runtime_error("OpenSSL SHA256 failed");
    return std::equal(bytes.begin()+21,bytes.end(),second);
}

inline bool decode(std::string_view text,Legacy& bytes) {
    if (text.size()>35 || text.find_first_not_of(base58)!=text.npos) return false;
    for (char c:text) if (!digit(bytes,base58.find(c))) return false;
    if (leading(text,'1')!=leading(bytes,0)) return false;
    return (bytes[0]==0 || bytes[0]==5) && valid_check(bytes);
}

// CashAddr specification, checksum over the mainnet prefix, zero separator and payload.
inline constexpr std::uint64_t step(std::uint64_t state,unsigned word) {
    const auto top=state>>35;
    state=((state & 0x07ffffffffULL)<<5)^word;
    for (unsigned i=0;i<5;++i) if ((top>>i)&1) state^=generators[i];
    return state;
}

inline constexpr std::uint64_t network() {
    std::uint64_t state=1;
    for (char c:prefix) state=step(state,c==':' ? 0 : c&31);
    return state;
}

inline std::uint64_t checksum(std::string_view words,bool encode) {
    auto state=network();
    for (char c:words) state=step(state,static_cast<unsigned>(base32.find(c)));
    if (encode) for (int i=0;i<8;++i) state=step(state,0);
    return state^1;
}

// Read five bits at a time, padding the 168-bit payload with two zero bits.
inline char symbol(const Legacy& bytes,unsigned bit) {
    const auto i=bit/8;
    const auto pair=(bytes[i]<<8) | (i+1<21 ? bytes[i+1] : 0);
    return base32[(pair>>(11-bit%8))&31];
}

inline std::string append_check(std::string words) {
    const auto check=checksum(words,true);
    for (int bit=35;bit>=0;bit-=5) words+=base32[(check>>bit)&31];
    return std::string(prefix)+words;
}

inline std::string encode(Legacy bytes) {
    bytes[0]=bytes[0]==5 ? 8 : 0;
    std::string words;
    for (unsigned bit=0;bit<168;bit+=5) words+=symbol(bytes,bit);
    return append_check(words);
}

inline bool padded(std::string_view words,unsigned bits) {
    const auto n=(bits+4)/5;
    const auto mask=(1u<<(5*n-bits))-1;
    return words.size()==n+8 && !(base32.find(words[n-1])&mask);
}

inline bool valid_cash(std::string_view words) {
    if (words.size()<2 || words.find_first_not_of(base32)!=words.npos) return false;
    if (base32.find(words[0])>1) return false; // type 0 or 1, reserved bit clear
    const auto size=hash_bytes[base32.find(words[1])>>2];
    return padded(words,8*(size+1)) && checksum(words,false)==0;
}

inline std::string lowercase(std::string text) {
    const auto lower=text.find_first_of("abcdefghijklmnopqrstuvwxyz");
    const auto upper=text.find_first_of("ABCDEFGHIJKLMNOPQRSTUVWXYZ");
    if (lower!=text.npos && upper!=text.npos) return {};
    for (char& c:text) if (c>='A' && c<='Z') c+='a'-'A';
    return text;
}

inline std::string cash(const std::string& text) {
    const auto normalized=lowercase(text);
    std::string_view words(normalized);
    if (words.substr(0,prefix.size())==prefix) words.remove_prefix(prefix.size());
    return valid_cash(words) ? std::string(prefix)+std::string(words) : std::string{};
}
} // namespace detail

inline std::string canonical(const std::string& text) {
    if (text.empty() || text.size()>detail::prefix.size()+104+8) return {};
    if (text[0]!='1' && text[0]!='3') return detail::cash(text);
    detail::Legacy bytes{};
    return detail::decode(text,bytes) ? detail::encode(bytes) : std::string{};
}

namespace detail {
inline void check_pair(const std::string& legacy,const std::string& expected) {
    if (canonical(legacy)!=expected || canonical(expected)!=expected ||
        canonical(expected.substr(prefix.size()))!=expected)
        throw std::runtime_error("BCH address vector failed: "+legacy);
}

inline void reject_invalid() {
    constexpr const char* invalid[]={"","1Dice115YcjDrPM9gXFW8iFV9S3j9MtERn","11Dice115YcjDrPM9gXFW8iFV9S3j9MtERm",
        "bitcoincash:qz9cq5qeguz30nuynwt2ulq6cxt6gfklfv2djqj9lg","bchtest:qz9cq5qeguz30nuynwt2ulq6cxt6gfklfv2djqj9lf",
        "bitcoincash:QZ9CQ5QEGUZ30NUYNWT2ULQ6CXT6GFKLFV2DJQJ9LF","3CWFddi6m4ndiGyKqzYvsFYagqDLPVMTz0"};
    for (const auto* text:invalid)
        if (!canonical(text).empty()) throw std::runtime_error("Invalid BCH address accepted");
}
} // namespace detail

// P2PKH from history/bch/bch-epochs.csv. P2SH from bitcoincash.org/spec/cashaddr.md.
inline void verify() {
    detail::check_pair("1Dice115YcjDrPM9gXFW8iFV9S3j9MtERm","bitcoincash:qz9cq5qeguz30nuynwt2ulq6cxt6gfklfv2djqj9lf");
    detail::check_pair("3CWFddi6m4ndiGyKqzYvsFYagqDLPVMTzC","bitcoincash:ppm2qsznhks23z7629mms6s4cwef74vcwvn0h829pq");
    if (canonical("BITCOINCASH:QZ9CQ5QEGUZ30NUYNWT2ULQ6CXT6GFKLFV2DJQJ9LF")!="bitcoincash:qz9cq5qeguz30nuynwt2ulq6cxt6gfklfv2djqj9lf")
        throw std::runtime_error("Uppercase BCH address failed");
    detail::reject_invalid();
}
} // namespace bch_address
