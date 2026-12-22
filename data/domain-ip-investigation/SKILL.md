---
name: domain-ip-investigation
description: >-
  域名/IP 网络信息排查工具。输入域名或 IP 地址，输出服务器 IP、地理位置、
  DNS 记录、CDN 检测、WHOIS 注册信息、ISP/ASN、ICP 备案、站点可用性
  和 SSL 证书等结构化报告。适用于 CDN 溯源、服务器定位、域名托管商识别、
  备案核查等场景。
---

# Domain/IP Investigation Skill

## 依赖检查

运行前确保以下命令可用：

```bash
# macOS
brew install bind whois openssl curl python3

# Ubuntu/Debian
sudo apt install dnsutils whois openssl curl python3

# CentOS/RHEL
sudo yum install bind-utils whois openssl curl python3
```

## 使用方法

```bash
# 查询域名
./scripts/investigate.sh example.com

# 查询 IP
./scripts/investigate.sh 8.8.8.8

# 查询并保存报告到文件
./scripts/investigate.sh example.com /tmp/report.txt
```

## 不依赖脚本的手动排查流程

如果环境没有 bash 或脚本无法运行，也可以按以下步骤手动排查：

### 1. DNS 记录查询

```bash
# Nameserver
nslookup -type=NS <domain> +short

# A / AAAA
dig A <domain> +short
dig AAAA <domain> +short

# CNAME（CDN 检测关键）
dig CNAME <domain> +short

# MX / TXT
dig MX <domain> +short
dig TXT <domain> +short
```

### 2. CDN / 反向代理检测

**CNAME 特征匹配：**

| CNAME 关键词 | CDN/服务商 |
|---|---|
| `cdn.dnsv1.com` / `tdnsv` | 腾讯云 CDN |
| `cloudflare.com` | Cloudflare |
| `akamai` / `akamaiedge.net` | Akamai |
| `cloudfront.net` | AWS CloudFront |
| `fastly.net` | Fastly |
| `azure` / `trafficmanager` | Azure / Microsoft CDN |
| `kunlun*.com` | 阿里云 CDN |
| `cdn.baidu.com` | 百度云 CDN |
| `cdngslb` / `wscdns` | 网宿 CDN |
| `cdn.jd.com` | 京东云 CDN |
| `cdn火山` / `volccdn` | 火山引擎 CDN |
| `cdn.*` / `edgesuite` | 通用 CDN 别名 |

**NS 域名推断服务商（当无 CNAME 时）：**

| NS 域名 | 云服务商/DNS | 推测服务器 |
|---|---|---|
| `*.hichina.com` | 阿里云（万网） | 阿里云 |
| `*.alidns.com` | 阿里云 DNS | 阿里云 |
| `*.dnspod.net` | 腾讯云 DNSPod | 腾讯云 |
| `*.cloudflare.com` | Cloudflare | Cloudflare |
| `*.awsdns-*` | AWS Route 53 | AWS |
| `*.google` / `*.googledomains` | Google Cloud DNS | Google Cloud |
| `*.azure-dns` | Azure DNS | Azure |
| `*.huaweicloud-dns` | 华为云 DNS | 华为云 |
| `*.volcdns.com` | 火山引擎 DNS | 火山引擎 |
| `*.baidu.com` | 百度自有 DNS | 百度 |
| `*.jd.com` | 京东云 DNS | 京东云 |
| `*.qcloud.com` | 腾讯云 DNS | 腾讯云 |
| `*.dnshom.com` | 西部数码 DNS | 西部数码 |

**HTTP Header 判断：**

```bash
curl -sI https://<domain> | grep -iE "Server|Via|CF-Ray|X-Cache|X-Served-By"
```

### 3. IP 地理位置 & ISP

```bash
# 在线 API（推荐，支持中文）
curl -s "http://ip-api.com/json/<IP>?lang=zh-CN"

# 离线方式
whois <IP>
```

### 4. WHOIS 域名注册信息

```bash
whois <domain>
```

**国际域名关键字段：**
`Registrar`, `Creation Date`, `Registry Expiry Date`, `Name Server`, `Registrant Organization`, `Registrant Name`

**.cn 域名（CNNIC）关键字段：**
`Domain Name`, `Registrant`（注册人姓名）, `Sponsoring Registrar`（注册商）, `Registration Time`, `Expiration Time`, `Domain Status`, `DNSSEC`

### 5. ICP 备案信息（.cn 域名专属）

**通过 WHOIS 查询：**
```bash
whois <domain>.cn
# 查找字段：
#   - 直接返回的 ICP 备案号（如：京ICP备xxxxxxxx号）
#   - 如果 WHOIS 中无备案号，可能未备案或信息未同步
```

**通过工信部系统核验：**
- 在线查询：https://beian.miit.gov.cn/
- WHOIS 中缺失 ICP 备案号时，需提示用户到工信部系统手动核验

### 6. 站点可用性检测

```bash
# HTTP 状态码
curl -s -o /dev/null -w '%{http_code}' --max-time 8 http://<domain>

# HTTPS 状态码
curl -sk -o /dev/null -w '%{http_code}' --max-time 8 https://<domain>

# HTTP 响应 Header（含重定向跟踪）
curl -sI -L --max-time 8 https://<domain> 2>/dev/null | head -20
```

**常见状态码含义：**
| 状态码 | 含义 |
|---|---|
| 200 | 站点正常 |
| 301/302 | 重定向 |
| 403 | 禁止访问 |
| 502 | 网关错误（后端服务不可用）|
| 503 | 服务不可用 |
| 000 | 连接失败（无响应/超时）|

### 7. SSL 证书（可选）

```bash
openssl s_client -connect <domain>:443 -servername <domain> 2>/dev/null </dev/null | openssl x509 -noout -subject -issuer -dates
```

### 8. 反向 DNS（IP 反查域名）

```bash
dig +short -x <IP>
```

## 报告输出结构

脚本的输出报告格式如下（可直接用于回复用户）：

```
======================================
  Domain/IP Investigation Report
  Target : example.com
  Time   : 2026-07-14 16:00:00 UTC
======================================

[INPUT] 域名: example.com

======================================
  DNS 记录
======================================
--- NS (Nameserver) ---
ns1.alidns.com.
ns2.alidns.com.

--- A (IPv4) ---
1.2.3.4

--- CNAME (别名) ---
example.com.cdn.dnsv1.com.

======================================
  CDN / 反向代理检测
======================================
CNAME 指向: example.com.cdn.dnsv1.com.
=> 检测: 腾讯云 CDN (dnsv1 / tdnsv)

--- NS 域名推断 ---
NS: ns1.alidns.com → 推测云服务商: 阿里云

--- HTTP 响应 Header 分析 ---
[Header] server: nginx
[Header] x-cache: HIT from CDN

======================================
  站点可用性检测
======================================
HTTP  状态: 200 OK
HTTPS 状态: 200 OK (SSL 有效)
站点状态  : ✅ 正常可访问

======================================
  IP 地理位置 & 运营服务商
======================================
--- IP: 1.2.3.4 ---
  国家/地区 : 中国
  省份     : 天津
  城市     : 天津
  ISP      : 腾讯云计算（北京）有限责任公司
  组织     : Tencent Cloud Computing (Beijing) Co., Ltd
  ASN      : AS45090
  PTR 反解  : (无)

======================================
  WHOIS 域名注册信息
======================================
Registrar       : Alibaba Cloud Computing Ltd. d/b/a HiChina (www.net.cn)
Creation Date   : 2015-01-08T19:32:59Z
Registry Expiry : 2027-01-08T19:32:59Z
Name Server     : VIP1.ALIDNS.COM / VIP2.ALIDNS.COM
Domain Status   : ok
Registrant      : ---
Registrant Org  : ---

======================================
  ICP 备案信息
======================================
WHOIS 备案号  : 京ICP备xxxxxxxx号
工信部查询    : https://beian.miit.gov.cn/

======================================
  SSL/TLS 证书信息
======================================
subject=CN = example.com
issuer=C = US, O = Let's Encrypt, CN = R3
notBefore=Jan  1 00:00:00 2026 GMT
notAfter=Apr  1 00:00:00 2026 GMT

======================================
  摘要
======================================
  域名        : example.com
  Nameserver  : VIP1.ALIDNS.COM VIP2.ALIDNS.COM
  IP 地址     : 1.2.3.4
  CNAME 指向  : example.com.cdn.dnsv1.com.
  地理位置    : 中国 - 天津
  运营商      : 腾讯云计算（北京）有限责任公司
  ICP 备案    : 京ICP备xxxxxxxx号
  站点状态    : ✅ 正常
  查询时间    : 2026-07-14 16:00:00
======================================
```

## 交互式排查步骤（供 agent 参考）

当用户问 "这个域名服务器在哪里" 时，按此流程操作：

```
Step 1: 解析输入 - 识别是域名还是 IP
Step 2: DNS 查询  - dig NS / A / CNAME / MX / TXT
Step 3: CDN 检测  - CNAME 特征 + NS 推断 + HTTP Header
Step 4: 站点可用 - HTTP/HTTPS 状态码 + 站点可用性判定
Step 5: IP 定位  - ip-api.com 或 whois 查 IP
Step 6: WHOIS    - 国际域名标准字段 / .cn CNNIC 中文字段
Step 7: ICP 备案 - .cn 域名查备案号，缺失时提示工信部核验
Step 8: SSL 证书 - openssl 检测证书信息（可选）
Step 9: 反向 DNS - PTR 反查（域名解析的 IP 也做 PTR）
Step 10: 汇总报告 - 按上方结构输出给用户
```
