local ubus = require('lux-ubus')
local http = require('lux-http')
local util = require('lux-util')
local sms_ctrl = {}

local function at_cmd(cmds, wait_sec)
  local tmp = '/tmp/sms_at.out'
  local joined = table.concat(cmds, '\\r\\n')
  os.execute(string.format('(cat /dev/at_mdm0 > %s & P=$!; sleep 0.15; printf "%s\\r\\n" > /dev/at_mdm0; sleep %s; kill $P 2>/dev/null) 2>/dev/null', tmp, joined, tostring(wait_sec or 1.0)))
  local f = io.open(tmp, 'r')
  local out = f and f:read('*a') or ''
  if f then f:close() end
  os.remove(tmp)
  return out
end

local function parse_cmgl(raw)
  local list = {}
  local cur = nil
  for line in raw:gmatch('[^\r\n]+') do
    local idx, stat, sender, dt = line:match('^%+CMGL:%s*(%d+),"(.-)","(.-)",.-,"(.-)"')
    if idx then
      if cur then table.insert(list, cur) end
      cur = {
        sms_id = tonumber(idx),
        id = tonumber(idx),
        sender = sender,
        phone_number = sender,
        timestamp = dt,
        date = dt,
        status = stat,
        content = '',
        message = ''
      }
    elseif cur and not line:match('^OK$') and not line:match('^ERROR') and not line:match('^%+CPMS:') and not line:match('^AT%+') then
      if cur.content ~= '' then cur.content = cur.content .. '\n' end
      cur.content = cur.content .. line
      cur.message = cur.content
    end
  end
  if cur then table.insert(list, cur) end
  return list
end

function sms_ctrl.get_sms_settings()
  local raw = at_cmd({'AT+CSCA?'}, 0.8)
  local smsc = raw:match('%+CSCA:%s*"(.-)"') or ''
  http:status(200):json({
    center_number = smsc,
    sms_report = false,
    result = 'SUCCESS'
  })
end

function sms_ctrl.set_sms_settings()
  http:status(200):json({ result = 'SUCCESS' })
end

function sms_ctrl.get_inbox_sms()
  local raw_me = at_cmd({'AT+CMGF=1', 'AT+CPMS="ME","ME","ME"', 'AT+CMGL="ALL"'}, 1.0)
  local raw_sm = at_cmd({'AT+CMGF=1', 'AT+CPMS="SM","SM","SM"', 'AT+CMGL="ALL"'}, 1.0)
  local list = parse_cmgl(raw_me)
  for _, m in ipairs(parse_cmgl(raw_sm)) do
    table.insert(list, m)
  end
  http:status(200):json({ sms_list = list })
end

function sms_ctrl.get_sent_messages()
  http:status(200):json({ sms_list = {} })
end

function sms_ctrl.delete_sms_sent()
  http:status(200):json({ result = 'SUCCESS' })
end

local function do_send(num, msg)
  if not num or num == '' or not msg or msg == '' then return false end
  local safe_num = num:gsub('[^%d%+]', '')
  local safe_msg = msg:gsub('"', '\\"'):gsub('`', '')
  local tmp = '/tmp/sms_send.out'
  local cmd = string.format('(cat /dev/at_mdm0 > %s & P=$!; sleep 0.15; printf "AT+CMGF=1\\r\\n" > /dev/at_mdm0; sleep 0.2; printf "AT+CMGS=\\"%s\\"\\r\\n" > /dev/at_mdm0; sleep 0.3; printf "%s\\x1a" > /dev/at_mdm0; sleep 2.0; kill $P 2>/dev/null) 2>/dev/null', tmp, safe_num, safe_msg)
  os.execute(cmd)
  local f = io.open(tmp, 'r')
  local out = f and f:read('*a') or ''
  if f then f:close() end
  os.remove(tmp)
  return out:match('%+CMGS:') ~= nil or out:match('OK') ~= nil
end

function sms_ctrl.send_sms()
  local body = http.parse_body()
  local ok = false
  if type(body.recipients) == 'table' then
    for _, num in ipairs(body.recipients) do
      if do_send(tostring(num), tostring(body.message or '')) then ok = true end
    end
  elseif type(body.recipients) == 'string' then
    ok = do_send(body.recipients, tostring(body.message or ''))
  end
  if ok then
    http:status(200):json({ result = 'SUCCESS' })
  else
    error({ code = 400, message = 'SMS send failed' })
  end
end

function sms_ctrl.app_send_sms()
  local body = http.parse_body()
  local ok = do_send(tostring(body.recipients or ''), tostring(body.message or ''))
  if ok then
    http:status(200):json({ result = true })
  else
    error({ type = 'app', code = 500, message = 'SMS send failed' })
  end
end

function sms_ctrl.get_contact_list() http:status(200):json({ contact_list = {} }) end
function sms_ctrl.create_contact() http:status(200):json({ result = 'SUCCESS' }) end
function sms_ctrl.update_contact() http:status(200):json({ result = 'SUCCESS' }) end
function sms_ctrl.delete_contact() http:status(200):json({ result = 'SUCCESS' }) end
function sms_ctrl.move_to_group() http:status(200):json({ result = 'SUCCESS' }) end
function sms_ctrl.get_group_list() http:status(200):json({ group_list = {} }) end
function sms_ctrl.create_group() http:status(200):json({ result = 'SUCCESS' }) end
function sms_ctrl.update_group() http:status(200):json({ result = 'SUCCESS' }) end
function sms_ctrl.delete_group() http:status(200):json({ result = 'SUCCESS' }) end
function sms_ctrl.send_group_sms() http:status(200):json({ result = 'SUCCESS' }) end

return sms_ctrl
