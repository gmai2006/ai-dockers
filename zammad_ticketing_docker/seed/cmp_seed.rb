# frozen_string_literal: true

# Local seed for the CMP help desk (rails runner; idempotent). Baked into the image by the
# Dockerfile; run by seed/seed.sh:
#
#   rails r /opt/zammad/contrib/cmp/cmp_seed.rb users    system settings, admin and agent, tokens
#   rails r /opt/zammad/contrib/cmp/cmp_seed.rb groups   agent access to the groups that
#                                                        zammad_configure.py created
#
# Prints CMP_<NAME>=<value> lines that seed.sh keeps in secrets.env. Local development only.

phase = ARGV.first || 'users'
UserInfo.current_user_id = 1

ADMIN_EMAIL = ENV.fetch('CMP_ADMIN_EMAIL', 'admin@cmp.local')
AGENT_EMAIL = ENV.fetch('CMP_AGENT_EMAIL', 'agent@cmp.local')
GROUPS      = ['Tier 1', 'Tier 2', 'Security'].freeze

def ensure_user(email, firstname, lastname, password, roles)
  user = User.find_by(email: email) || User.new(login: email, email: email)
  user.firstname = firstname
  user.lastname  = lastname
  user.active    = true
  user.password  = password if password.present? && (user.new_record? || ENV['CMP_RESET_PASSWORDS'] == 'true')
  user.roles     = Role.where(name: roles)
  user.save!
  user
end

# A persistent API token, found by its name, so a re-run prints the same value.
def ensure_token(user, name, permissions)
  token = Token.find_by(user_id: user.id, action: 'api', name: name)
  token ||= Token.create!(
    user_id:     user.id,
    action:      'api',
    name:        name,
    persistent:  true,
    preferences: { permission: permissions },
  )
  token.token
end

case phase
when 'users'
  # Skip the getting-started wizard: the system is set up from here.
  Setting.set('fqdn', ENV.fetch('CMP_FQDN', 'localhost:8090'))
  Setting.set('http_type', 'http')
  Setting.set('organization', 'CMP local help desk')
  Setting.set('system_init_done', true)

  admin = ensure_user(ADMIN_EMAIL, 'CMP', 'Admin', ENV.fetch('CMP_ADMIN_PASSWORD', ''), %w[Admin Agent])
  agent = ensure_user(AGENT_EMAIL, 'CMP', 'Agent', ENV.fetch('CMP_AGENT_PASSWORD', ''), %w[Agent])

  # Admin token: infra/helpdesk/zammad_configure.py and the tests' checks.
  puts "CMP_ADMIN_TOKEN=#{ensure_token(admin, 'cmp-configure', %w[admin ticket.agent])}"
  # Agent token: what the app uses (ZAMMAD_TOKEN): tickets, tags, articles, search.
  puts "CMP_AGENT_TOKEN=#{ensure_token(agent, 'cmp-app', %w[ticket.agent])}"
when 'groups'
  existing = Group.where(name: GROUPS).to_a
  missing  = GROUPS - existing.map(&:name)
  abort "Groups missing (run zammad_configure.py first): #{missing.join(', ')}" if missing.any?

  access = existing.to_h { |g| [g.name, ['full']] }
  [ADMIN_EMAIL, AGENT_EMAIL].each do |email|
    user = User.find_by!(email: email)
    user.group_names_access_map = access
    user.save!
  end
  puts "CMP_GROUPS=#{GROUPS.join(',')}"
else
  abort "Unknown phase #{phase} (users | groups)"
end
