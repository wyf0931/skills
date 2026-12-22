#!/usr/bin/env bash
set -euo pipefail

# ============================================================
# domain-ip-investigation - 通用域名/IP 网络信息排查工具
# 支持: DNS、CDN 检测、站点可用性、IP 地理、WHOIS(含 .cn)、
#       ICP 备案、SSL 证书、反向 DNS
# 用法: ./investigate.sh <domain.com> 或 ./investigate.sh <IP>
#       ./investigate.sh <target> [output_file]
# ============================================================

INPUT="${1:?Usage: $0 <domain-or-ip> [output_file]}"
REPORT_FILE="${2:-}"

# 判断输入是 IP 还是域名
is_ip() {
  [[ "$1" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]
}

# 判断是否 .cn 域名
is_cn_domain() {
  [[ "$1" =~ \.cn$ ]]
}

# ---- 临时文件收集 ----
TMPDIR="$(mktemp -d)"
trap 'rm -rf "$TMPDIR"' EXIT

OUTFILE="$TMPDIR/report.txt"

{
  echo "======================================"
  echo "  Domain/IP Investigation Report"
  echo "  Target : $INPUT"
  echo "  Time   : $(TZ=UTC date '+%Y-%m-%d %H:%M:%S UTC')"
  echo "======================================"
  echo ""
} >> "$OUTFILE"

# ============================================================
# 1. 基础输入判断
# ============================================================
{
  if is_ip "$INPUT"; then
    DOMAIN=""
    IP="$INPUT"
    echo "[INPUT] IP 地址: $IP"
    echo ""

    # IP 反查域名 (PTR)
    PTR=$(dig +short -x "$IP" 2>/dev/null | head -3)
    if [ -n "$PTR" ]; then
      echo "[PTR]  反向解析域名:"
      echo "$PTR" | sed 's/^/         /'
    else
      echo "[PTR]  无反向解析记录"
    fi
    echo ""
  else
    DOMAIN="$INPUT"
    echo "[INPUT] 域名: $DOMAIN"
    if is_cn_domain "$DOMAIN"; then
      echo "[TYPE] .cn 域名 → 将查询 CNNIC WHOIS + ICP 备案信息"
    fi
    echo ""
  fi
} >> "$OUTFILE"

# ============================================================
# 2. DNS 记录查询
# ============================================================
resolve_section() {
  local label="$1" type="$2" target="${3:-$DOMAIN}"
  {
    echo "--- $label ---"
    local result
    result=$(dig +short "$type" "$target" 2>/dev/null)
    if [ -n "$result" ]; then
      echo "$result"
    else
      echo "（无记录）"
    fi
    echo ""
  } >> "$OUTFILE"
}

if [ -n "$DOMAIN" ]; then
  {
    echo "======================================"
    echo "  DNS 记录"
    echo "======================================"
  } >> "$OUTFILE"

  resolve_section "NS (Nameserver)" "NS"
  resolve_section "A (IPv4)" "A"
  resolve_section "AAAA (IPv6)" "AAAA"
  resolve_section "CNAME (别名)" "CNAME"
  resolve_section "MX (邮件服务器)" "MX"
  resolve_section "TXT (文本记录)" "TXT"

  # ---- 获取 IP 列表（用于后续地理位置查询）----
  # 兼容 bash 3.x (macOS): 不使用 mapfile
  IPS=()
  while IFS= read -r line; do
    [ -n "$line" ] && IPS+=("$line")
  done < <(dig +short A "$DOMAIN" 2>/dev/null)
  if [ ${#IPS[@]} -eq 0 ]; then
    while IFS= read -r line; do
      [ -n "$line" ] && IPS+=("$line")
    done < <(dig +short AAAA "$DOMAIN" 2>/dev/null)
  fi
fi

# ============================================================
# 3. CDN 检测
# ============================================================
if [ -n "$DOMAIN" ]; then
  {
    echo "======================================"
    echo "  CDN / 反向代理检测"
    echo "======================================"
  } >> "$OUTFILE"

  # 3a. 通过 CNAME 检测
  CNAME_REC=$(dig +short CNAME "$DOMAIN" 2>/dev/null | head -1)
  if [ -n "$CNAME_REC" ]; then
    {
      echo "CNAME 指向: $CNAME_REC"
      # 扩展 CDN 特征库
      local_cname="$CNAME_REC"
      case "$local_cname" in
        *cdn.dnsv1.com*|*tdnsv*)    echo "=> 检测: 腾讯云 CDN (dnsv1 / tdnsv)" ;;
        *cloudflare*)               echo "=> 检测: Cloudflare CDN" ;;
        *akamai*|*akamaiedge*)      echo "=> 检测: Akamai CDN" ;;
        *fastly*)                   echo "=> 检测: Fastly CDN" ;;
        *cloudfront*)               echo "=> 检测: AWS CloudFront CDN" ;;
        *azure*|*trafficmanager*)   echo "=> 检测: Azure / Microsoft CDN" ;;
        *kunlun*.com*)              echo "=> 检测: 阿里云 CDN (kunlun)" ;;
        *cdn.baidu.com*)            echo "=> 检测: 百度云 CDN" ;;
        *cdngslb*|*wscdns*)         echo "=> 检测: 网宿 CDN (WangSu)" ;;
        *cdn.jd.com*)               echo "=> 检测: 京东云 CDN" ;;
        *volccdn*|*volcdns*)        echo "=> 检测: 火山引擎 CDN" ;;
        *cdn.*|*edgesuite*)         echo "=> 检测: 可能为 CDN 别名" ;;
        *dualstack*)                echo "=> 检测: AWS 服务" ;;
        *)                          echo "=> 未匹配已知 CDN 特征" ;;
      esac
    } >> "$OUTFILE"
  else
    echo "无 CNAME 记录（A 记录直连，非 CDN 别名）" >> "$OUTFILE"
  fi
  echo "" >> "$OUTFILE"

  # 3b. NS 域名推断云服务商
  {
    echo "--- NS 域名推断云服务商 ---"
    NS_LIST=$(dig +short NS "$DOMAIN" 2>/dev/null | head -2)
    if [ -n "$NS_LIST" ]; then
      detected_ns_provider=""
      while IFS= read -r ns; do
        [ -z "$ns" ] && continue
        # 去掉尾部点号以匹配
        ns_trim=$(echo "$ns" | sed 's/\.$//')
        ns_lower=$(echo "$ns_trim" | tr '[:upper:]' '[:lower:]')
        case "$ns_lower" in
          *.hichina.com) provider="阿里云（万网）" ;;
          *.alidns.com)  provider="阿里云 DNS" ;;
          *.dnspod.net)  provider="腾讯云 DNSPod" ;;
          *.cloudflare.com) provider="Cloudflare" ;;
          *.awsdns-*)    provider="AWS Route 53" ;;
          *.google.*|*.googledomains.*) provider="Google Cloud DNS" ;;
          *.azure-dns.*) provider="Azure DNS" ;;
          *.huaweicloud-dns.*) provider="华为云 DNS" ;;
          *.volcdns.com) provider="火山引擎 DNS" ;;
          *.baidu.com)   provider="百度自有 DNS" ;;
          *.jd.com)      provider="京东云 DNS" ;;
          *.qcloud.com)  provider="腾讯云 DNS" ;;
          *.dnshom.com)  provider="西部数码 DNS" ;;
          *) provider="未知" ;;
        esac
        echo "NS: $ns → 推测云服务商: $provider"
        if [ -z "$detected_ns_provider" ] && [ "$provider" != "未知" ]; then
          detected_ns_provider="$provider"
        fi
      done <<< "$NS_LIST"
    else
      echo "无法获取 NS 记录"
    fi
  } >> "$OUTFILE"
  echo "" >> "$OUTFILE"

  # 3c. HTTP Header 检测
  {
    echo "--- HTTP 响应 Header 分析 ---"
    if command -v curl &>/dev/null; then
      HEADER_OUT=$( { curl -skI -L --max-time 8 "https://$DOMAIN" 2>/dev/null || curl -sI -L --max-time 8 "http://$DOMAIN" 2>/dev/null; } || true )
      if [ -n "$HEADER_OUT" ]; then
        while IFS= read -r line; do
          lower=$(echo "$line" | tr '[:upper:]' '[:lower:]')
          case "$lower" in
            server:*)           echo "[Header] $line" ;;
            x-powered-by:*)     echo "[Header] $line" ;;
            cf-ray:*)           echo "[Header] $line" ;;
            x-cache:*)          echo "[Header] $line" ;;
            via:*)              echo "[Header] $line" ;;
            x-served-by:*)      echo "[Header] $line" ;;
            x-amz-cf-*)         echo "[Header] $line" ;;
            age:*)              echo "[Header] $line" ;;
            x-nginx-cache:*)    echo "[Header] $line" ;;
            ali-swift:*)        echo "[Header] $line" ;;
            x-tengine:*)        echo "[Header] $line" ;;
            x-dcdn-origin:*)    echo "[Header] $line" ;;
          esac
        done <<< "$HEADER_OUT"
      else
        echo "无法获取 HTTP 响应（超时或拒绝连接）"
      fi
    else
      echo "curl 不可用，跳过 HTTP header 检测"
    fi
  } >> "$OUTFILE"
  echo "" >> "$OUTFILE"
fi

# ============================================================
# 4. 站点可用性检测（仅域名）
# ============================================================
if [ -n "$DOMAIN" ] && command -v curl &>/dev/null; then
  {
    echo "======================================"
    echo "  站点可用性检测"
    echo "======================================"
  } >> "$OUTFILE"

  # HTTP（忽略 curl 错误码，只要 http_code 输出）
  HTTP_CODE=$(curl -s -o /dev/null -w '%{http_code}' --connect-timeout 5 --max-time 8 "http://$DOMAIN" 2>/dev/null || true)
  [ -z "$HTTP_CODE" ] && HTTP_CODE="000"
  # HTTPS（-k 跳过证书验证，忽略连接失败）
  HTTPS_CODE=$(curl -sk -o /dev/null -w '%{http_code}' --connect-timeout 5 --max-time 8 "https://$DOMAIN" 2>/dev/null || true)
  [ -z "$HTTPS_CODE" ] && HTTPS_CODE="000"
  
  {
    # 状态码描述
    describe_code() {
      case "$1" in
        200) echo "200 OK" ;;
        201) echo "201 Created" ;;
        301) echo "301 Moved Permanently" ;;
        302) echo "302 Found (临时重定向)" ;;
        304) echo "304 Not Modified" ;;
        400) echo "400 Bad Request" ;;
        401) echo "401 Unauthorized" ;;
        403) echo "403 Forbidden (禁止访问)" ;;
        404) echo "404 Not Found" ;;
        500) echo "500 Internal Server Error" ;;
        502) echo "502 Bad Gateway (网关错误)" ;;
        503) echo "503 Service Unavailable" ;;
        504) echo "504 Gateway Timeout" ;;
        000) echo "000 连接失败（无响应/超时）" ;;
        *)   echo "$1" ;;
      esac
    }

    echo "HTTP  状态: $(describe_code "$HTTP_CODE")"
    echo "HTTPS 状态: $(describe_code "$HTTPS_CODE")"
    echo ""

    # 综合判定
    BEST_CODE="$HTTP_CODE"
    [ "$HTTPS_CODE" != "000" ] && [ "$HTTP_CODE" = "000" ] && BEST_CODE="$HTTPS_CODE"
    [ "$HTTPS_CODE" != "000" ] && [ "$HTTP_CODE" != "000" ] && BEST_CODE="$HTTPS_CODE"

    echo "--- 站点状态判定 ---"
    case "$BEST_CODE" in
      200|201)
        echo "站点状态  : ✅ 正常可访问"
        ;;
      301|302)
        echo "站点状态  : ⚠️ 重定向 ($BEST_CODE)，可能正在迁移或使用 CDN"
        ;;
      403)
        echo "站点状态  : ⚠️ 403 禁止访问（可能需登录/地域限制/WAF 拦截）"
        ;;
      404)
        echo "站点状态  : ⚠️ 404 页面不存在"
        ;;
      500|502|503|504)
        echo "站点状态  : ❌ 服务器错误 ($BEST_CODE)，站点不可用"
        ;;
      000)
        echo "站点状态  : ❌ 无法连接（无响应/超时/端口未开放）"
        ;;
      *)
        echo "站点状态  : ⚠️ 异常状态 ($BEST_CODE)"
        ;;
    esac
  } >> "$OUTFILE"
  echo "" >> "$OUTFILE"
fi

# ============================================================
# 5. IP 地理位置 + ISP 信息
# ============================================================
{
  echo "======================================"
  echo "  IP 地理位置 & 运营服务商"
  echo "======================================"
} >> "$OUTFILE"

# 收集待查 IP
QUERY_IPS=()
if [ -n "$DOMAIN" ]; then
  for ip in "${IPS[@]}"; do
    QUERY_IPS+=("$ip")
  done
else
  QUERY_IPS+=("$IP")
fi

if [ ${#QUERY_IPS[@]} -eq 0 ] && [ -n "$IP" ]; then
  QUERY_IPS+=("$IP")
fi

for query_ip in "${QUERY_IPS[@]}"; do
  {
    echo "--- IP: $query_ip ---"
    # 用 ip-api.com 免费接口（中文）
    GEO=$(curl -s --max-time 5 "http://ip-api.com/json/$query_ip?lang=zh-CN" 2>/dev/null || true)
    [ -z "$GEO" ] && GEO='{"status":"fail"}'
    STATUS=$(echo "$GEO" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('status','fail'))" 2>/dev/null || echo "fail")

    if [ "$STATUS" = "success" ]; then
      COUNTRY=$(echo "$GEO"    | python3 -c "import sys,json; print(json.load(sys.stdin).get('country',''))" 2>/dev/null)
      REGION=$(echo "$GEO"     | python3 -c "import sys,json; print(json.load(sys.stdin).get('regionName',''))" 2>/dev/null)
      CITY=$(echo "$GEO"       | python3 -c "import sys,json; print(json.load(sys.stdin).get('city',''))" 2>/dev/null)
      ISP=$(echo "$GEO"        | python3 -c "import sys,json; print(json.load(sys.stdin).get('isp',''))" 2>/dev/null)
      ORG=$(echo "$GEO"        | python3 -c "import sys,json; print(json.load(sys.stdin).get('org',''))" 2>/dev/null)
      AS=$(echo "$GEO"         | python3 -c "import sys,json; print(json.load(sys.stdin).get('as',''))" 2>/dev/null)
      LAT=$(echo "$GEO"        | python3 -c "import sys,json; print(json.load(sys.stdin).get('lat',''))" 2>/dev/null)
      LON=$(echo "$GEO"        | python3 -c "import sys,json; print(json.load(sys.stdin).get('lon',''))" 2>/dev/null)

      echo "  国家/地区 : $COUNTRY"
      echo "  省份     : $REGION"
      echo "  城市     : $CITY"
      echo "  ISP      : $ISP"
      echo "  组织     : $ORG"
      echo "  ASN      : $AS"
      echo "  坐标     : $LAT, $LON"
    else
      echo "  地理位置查询失败（可使用 whois 补充）"
    fi

    # PTR 反向解析
    PTR_RESULT=$(dig +short -x "$query_ip" 2>/dev/null | head -1)
    if [ -n "$PTR_RESULT" ]; then
      echo "  PTR 反解  : $PTR_RESULT"
    else
      echo "  PTR 反解  : (无)"
    fi

    echo ""
  } >> "$OUTFILE"
done

# ============================================================
# 6. WHOIS 信息（仅域名）
# ============================================================
if [ -n "$DOMAIN" ]; then
  {
    echo "======================================"
    echo "  WHOIS 域名注册信息"
    echo "======================================"
    if command -v whois &>/dev/null; then
      WHOIS_OUT=$(whois "$DOMAIN" 2>/dev/null || true)

      if is_cn_domain "$DOMAIN"; then
        # ---- .cn 域名：解析 CNNIC 中文字段 ----
        echo "（.cn 域名 - CNNIC WHOIS）"
        echo ""
        
        # 提取 CNNIC 特有字段
        cn_field() {
          echo "$WHOIS_OUT" | grep -iE "^${1}:" | head -1 | sed "s/^${1}:[[:space:]]*//i" | sed 's/[[:space:]]*$//'
        }

        DOMAIN_NAME=$(cn_field "Domain Name")
        REGISTRANT=$(cn_field "Registrant")
        REGISTRANT_EMAIL=$(cn_field "Registrant Contact Email")
        SPONSOR=$(cn_field "Sponsoring Registrar")
        REG_TIME=$(cn_field "Registration Time")
        EXP_TIME=$(cn_field "Expiration Time")
        DOMAIN_STATUS=$(cn_field "Domain Status")
        DNSSEC=$(cn_field "DNSSEC")
        ROID=$(cn_field "ROID")

        [ -n "$DOMAIN_NAME" ] && echo "域名名称      : $DOMAIN_NAME"
        [ -n "$ROID" ] && echo "ROID          : $ROID"
        [ -n "$REGISTRANT" ] && echo "注册人        : $REGISTRANT"
        [ -n "$REGISTRANT_EMAIL" ] && echo "注册人邮箱    : $REGISTRANT_EMAIL"
        [ -n "$SPONSOR" ] && echo "注册商        : $SPONSOR"
        [ -n "$REG_TIME" ] && echo "注册时间      : $REG_TIME"
        [ -n "$EXP_TIME" ] && echo "到期时间      : $EXP_TIME"
        [ -n "$DOMAIN_STATUS" ] && echo "域名状态      : $DOMAIN_STATUS"
        [ -n "$DNSSEC" ] && echo "DNSSEC        : $DNSSEC"

        # Name Server（可能多行）
        NS_LINES=$(echo "$WHOIS_OUT" | grep -iE "^Name Server:" | sed 's/^Name Server:[[:space:]]*//i' | sed 's/[[:space:]]*$//' | tr '\n' ' /' | sed 's/ $//')
        [ -n "$NS_LINES" ] && echo "Name Server   : $NS_LINES"

      else
        # ---- 国际域名：标准 WHOIS 字段 ----
        echo "$WHOIS_OUT" | grep -iE "^(Domain Name|Registry Domain ID|Registrar:|Registrar WHOIS Server|Registrar URL|Creation Date|Registry Expiry Date|Registrar Registration Expiration Date|Registrar IANA ID|Registrant (Name|Organization|Email|Country)|Admin (Name|Organization|Email)|Tech (Name|Organization|Email)|Name Server|DNSSEC|Domain Status|Updated Date)" | head -30 | sort -u || echo "（无法解析 WHOIS 信息）"
      fi
    else
      echo "whois 命令不可用，无法获取域名注册信息"
    fi
    echo ""
  } >> "$OUTFILE"
fi

# ============================================================
# 7. ICP 备案信息（.cn 域名专属）
# ============================================================
if [ -n "$DOMAIN" ] && is_cn_domain "$DOMAIN"; then
  {
    echo "======================================"
    echo "  ICP 备案信息"
    echo "======================================"
  } >> "$OUTFILE"

  # 复用 WHOIS_OUT（已在前面的 WHOIS section 查询过）
  ICP_NUM=""
  if [ -n "${WHOIS_OUT:-}" ]; then
    # 尝试匹配 ICP 备案号格式（必须包含 ICP/备/证 等关键字）
    ICP_NUM=$(echo "$WHOIS_OUT" | grep -oiE '[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤川青藏琼宁]ICP[备证][0-9]{6,}号?-?[0-9]*号?' | head -1 || true)
    # 也尝试英文字段名（排除日期格式 YYYY-MM）
    if [ -z "$ICP_NUM" ]; then
      ICP_NUM=$(echo "$WHOIS_OUT" | grep -iE "^(ICP|备案)" | grep -oE 'ICP[备证][0-9]{6,}' | head -1 || true)
    fi
  fi

  {
    if [ -n "$ICP_NUM" ]; then
      echo "WHOIS 备案号  : $ICP_NUM"
      echo "工信部查询    : https://beian.miit.gov.cn/"
    else
      echo "WHOIS 备案号  : ⚠️ 未返回 ICP 备案号"
      echo ""
      echo "  说明：.cn 域名正常运营应包含 ICP 备案号。WHOIS 中缺失可能因为："
      echo "  1. 域名尚未完成 ICP 备案"
      echo "  2. 备案信息未同步到 WHOIS 数据源"
      echo "  3. 备案已被注销"
      echo ""
      echo "  建议到工信部备案系统手动核验："
      echo "  👉 https://beian.miit.gov.cn/"
    fi
    echo ""
  } >> "$OUTFILE"
fi

# ============================================================
# 8. SSL 证书信息
# ============================================================
if [ -n "$DOMAIN" ]; then
  {
    echo "======================================"
    echo "  SSL/TLS 证书信息"
    echo "======================================"
    if command -v openssl &>/dev/null; then
      SSL_OUT=$(echo | openssl s_client -connect "${DOMAIN}:443" -servername "$DOMAIN" 2>/dev/null </dev/null | openssl x509 -noout -subject -issuer -dates -ext subjectAltName 2>/dev/null || true)
      if [ -n "$SSL_OUT" ]; then
        echo "$SSL_OUT" | head -20
      else
        echo "⚠️ 无法获取 SSL 证书（HTTPS 不可用或未配置证书）"
      fi
    else
      echo "openssl 不可用，跳过证书检测"
    fi
    echo ""
  } >> "$OUTFILE"
fi

# ============================================================
# 9. 总结摘要
# ============================================================
{
  echo "======================================"
  echo "  摘要"
  echo "======================================"
  if [ -n "$DOMAIN" ]; then
    echo "  域名        : $DOMAIN"
    # NS
    NS=$(dig +short NS "$DOMAIN" 2>/dev/null | head -3 | tr '\n' ' ' | sed 's/ $//')
    [ -n "$NS" ] && echo "  Nameserver  : $NS"
    # IPs
    [ ${#IPS[@]:-0} -gt 0 ] && echo "  IP 地址     : ${IPS[*]}"
    # CNAME
    [ -n "${CNAME_REC:-}" ] && echo "  CNAME 指向  : $CNAME_REC"
  else
    echo "  IP 地址     : $IP"
    [ -n "${PTR:-}" ] && echo "  反解域名   : $(echo "$PTR" | head -1)"
  fi
  # 通过 IP 查到的 ISP/位置取第一个
  if [ ${#QUERY_IPS[@]} -gt 0 ]; then
    GEO=$(curl -s --max-time 5 "http://ip-api.com/json/${QUERY_IPS[0]}?lang=zh-CN" 2>/dev/null || echo '{"status":"fail"}')
    STATUS=$(echo "$GEO" | python3 -c "import sys,json; print(json.load(sys.stdin).get('status','fail'))" 2>/dev/null || echo "fail")
    if [ "$STATUS" = "success" ]; then
      CTY=$(echo "$GEO"  | python3 -c "import sys,json; print(json.load(sys.stdin)['country'])" 2>/dev/null)
      CI=$(echo "$GEO"   | python3 -c "import sys,json; print(json.load(sys.stdin)['city'])" 2>/dev/null)
      ISP=$(echo "$GEO"  | python3 -c "import sys,json; print(json.load(sys.stdin)['isp'])" 2>/dev/null)
      echo "  地理位置    : $CTY - $CI"
      echo "  运营商      : $ISP"
    fi
  fi

  # ICP
  if [ -n "${ICP_NUM:-}" ]; then
    echo "  ICP 备案    : $ICP_NUM"
  elif [ -n "$DOMAIN" ] && is_cn_domain "$DOMAIN"; then
    echo "  ICP 备案    : ⚠️ WHOIS 中未见（建议到工信部核验）"
  fi

  # 站点可用性
  if [ -n "${HTTP_CODE:-}" ]; then
    if [ "$BEST_CODE" = "200" ] || [ "$BEST_CODE" = "201" ]; then
      echo "  站点状态    : ✅ 正常"
    elif [ "$BEST_CODE" = "000" ]; then
      echo "  站点状态    : ❌ 无法连接"
    elif [ "$BEST_CODE" -ge 500 ] 2>/dev/null; then
      echo "  站点状态    : ❌ 服务器错误 ($BEST_CODE)"
    else
      echo "  站点状态    : ⚠️ $BEST_CODE"
    fi
  fi

  echo "  查询时间    : $(TZ=UTC date '+%Y-%m-%d %H:%M:%S UTC')"
  echo "======================================"
} >> "$OUTFILE"

# ============================================================
# 输出
# ============================================================
cat "$OUTFILE"

# 如果指定了报告文件，写入
if [ -n "$REPORT_FILE" ]; then
  cp "$OUTFILE" "$REPORT_FILE"
  echo ""
  echo "报告已保存至: $REPORT_FILE" >&2
fi
